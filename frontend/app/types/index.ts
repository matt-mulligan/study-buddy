import type { components } from './api'

type Schemas = components['schemas']

export type CollectionSummary = Schemas['CollectionSummary']
export type SectionSummary = Schemas['SectionSummary']
export type ImportPreview = Schemas['ImportPreview']
export type Sample = Schemas['Sample']
export type Phrase = Schemas['Phrase']
export type Question = Schemas['Question']
export type StudySession = Schemas['StudySession']
export type Result = 'wrong' | 'partial' | 'right'
