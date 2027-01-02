import type { components } from './api'

type Schemas = components['schemas']

export type CollectionSummary = Schemas['CollectionSummary']
export type SectionSummary = Schemas['SectionSummary']
export type ImportPreview = Schemas['ImportPreview']
export type Sample = Schemas['Sample']
export type Phrase = Schemas['Phrase']
export type Question = Schemas['Question']
export type Typing = Schemas['Typing']
export type StudySession = Schemas['StudySession']
export type Waiting = Schemas['Waiting']
export type Config = Schemas['Config']
export type AttemptRequest = Schemas['AttemptRequest']
export type Result = AttemptRequest['marks'][number]
