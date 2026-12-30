"""Keeps collections in the database, in the same shape as a collection file."""

from collections import defaultdict
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app import models, schemas
from app.services.collections import all_sections


def lock(db: Session, user_id: UUID) -> None:
    """Makes other imports for this user wait until this one is finished."""
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"library:{user_id}", 0))))


def find(db: Session, user_id: UUID, key: str) -> models.Collection | None:
    return db.scalar(select(models.Collection).filter_by(user_id=user_id, key=key))


def load(db: Session, user_id: UUID, key: str) -> schemas.Collection | None:
    row = find(db, user_id, key)
    return read(db, [row])[0] if row else None


def load_all(db: Session, user_id: UUID) -> list[schemas.Collection]:
    rows = db.scalars(select(models.Collection).filter_by(user_id=user_id)).all()
    return read(db, sorted(rows, key=lambda c: (c.name.casefold(), c.key)))


def read(db: Session, rows: list[models.Collection]) -> list[schemas.Collection]:
    """What is saved has been checked already, so this skips the checks."""
    ids = [row.id for row in rows]

    def children(model):
        found = defaultdict(list)
        for child in db.scalars(select(model).where(model.collection_id.in_(ids)).order_by(model.position)):
            found[child.collection_id].append(child)
        return found

    sections, item_types, items = children(models.Section), children(models.ItemType), children(models.Item)
    templates = defaultdict(list)
    type_ids = [t.id for types in item_types.values() for t in types]
    query = select(models.Template).where(models.Template.item_type_id.in_(type_ids))
    for template in db.scalars(query.order_by(models.Template.position)):
        templates[template.item_type_id].append(template)

    def build(row: models.Collection) -> schemas.Collection:
        paths = section_paths(sections[row.id])
        types = [
            schemas.ItemType.model_construct(
                key=t.key,
                name=t.name,
                fields=[schemas.FieldDef.model_validate(f) for f in t.fields],
                templates=[
                    schemas.Template.model_construct(
                        **{name: getattr(m, name) for name in schemas.Template.model_fields}
                    )
                    for m in templates[t.id]
                ],
            )
            for t in item_types[row.id]
        ]
        type_of = {t.id: built for t, built in zip(item_types[row.id], types, strict=True)}
        return schemas.Collection.model_construct(
            version=1,
            key=row.key,
            name=row.name,
            description=row.description,
            lang=row.lang,
            item_types=types,
            sections=[schemas.Section.model_construct(path=paths[s.id], name=s.name) for s in sections[row.id]],
            items=[
                schemas.Item.model_construct(
                    key=i.key,
                    type=type_of[i.item_type_id].key,
                    section=paths.get(i.section_id),
                    # Postgres does not keep the order of values, so use the order of the fields.
                    values={f.key: i.values[f.key] for f in type_of[i.item_type_id].fields if f.key in i.values},
                    tags=i.tags,
                )
                for i in items[row.id]
            ],
        )

    return [build(row) for row in rows]


def section_paths(sections: list[models.Section]) -> dict[UUID, str]:
    by_id = {s.id: s for s in sections}

    def path(section: models.Section) -> str:
        return f"{path(by_id[section.parent_id])}/{section.key}" if section.parent_id else section.key

    return {s.id: path(s) for s in sections}


def save(db: Session, user_id: UUID, new: schemas.Collection) -> None:
    """Makes the saved collection match. Rows are updated in place, as progress belongs to them."""
    row = find(db, user_id, new.key)
    if row is None:
        row = models.Collection(user_id=user_id, key=new.key)
        db.add(row)
    row.name, row.description, row.lang = new.name, new.description, new.lang
    db.flush()

    def saved(model, **where):
        return {r.key: r for r in db.scalars(select(model).filter_by(**where))}

    def put(model, existing, parent, key, values):
        found = existing.pop(key, None)
        if found is None:
            found = model(key=key, **parent)
            db.add(found)
        for name, value in values.items():
            if getattr(found, name) != value:
                setattr(found, name, value)
        return found

    old_sections = list(db.scalars(select(models.Section).filter_by(collection_id=row.id)))
    paths = section_paths(old_sections)
    sections_by_path = {paths[s.id]: s for s in old_sections}
    sections: dict[str, models.Section] = {}
    used = [i.section for i in new.items if i.section]
    for position, section in enumerate(all_sections(new.sections, used)):
        parent, _, key = section.path.rpartition("/")
        found = sections_by_path.pop(section.path, None)
        if found is None:
            found = models.Section(collection_id=row.id, key=key, parent_id=sections[parent].id if parent else None)
            db.add(found)
        found.name, found.position = section.name, position
        if found.id is None:
            db.flush()
        sections[section.path] = found

    old_types = saved(models.ItemType, collection_id=row.id)
    types: dict[str, models.ItemType] = {}
    for position, t in enumerate(new.item_types):
        fields = [f.model_dump(by_alias=True, exclude_defaults=True) for f in t.fields]
        values = {"name": t.name, "fields": fields, "position": position}
        types[t.key] = put(models.ItemType, old_types, {"collection_id": row.id}, t.key, values)
        db.flush()
        type_id = types[t.key].id
        old_templates = saved(models.Template, item_type_id=type_id)
        for place, template in enumerate(t.templates):
            values = {**template.model_dump(exclude={"key"}), "position": place}
            put(models.Template, old_templates, {"item_type_id": type_id}, template.key, values)
        for unwanted in old_templates.values():
            db.delete(unwanted)

    old_items = saved(models.Item, collection_id=row.id)
    for position, item in enumerate(new.items):
        values = {
            "item_type_id": types[item.type].id,
            "section_id": sections[item.section].id if item.section else None,
            "values": item.values,
            "tags": item.tags,
            "position": position,
        }
        put(models.Item, old_items, {"collection_id": row.id}, item.key, values)
    for unwanted in old_items.values():
        db.delete(unwanted)
    db.flush()

    # Last, as items may have just moved out of these. Deleting one also deletes what is inside it.
    for model, unwanted in ((models.ItemType, old_types), (models.Section, sections_by_path)):
        db.execute(delete(model).where(model.id.in_([r.id for r in unwanted.values()])))


def remove(db: Session, user_id: UUID, key: str) -> bool:
    return db.execute(delete(models.Collection).filter_by(user_id=user_id, key=key)).rowcount > 0
