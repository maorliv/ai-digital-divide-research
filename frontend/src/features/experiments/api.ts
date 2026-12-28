import { apiRequest } from '../../shared/api/index.ts';
import type { components } from '../../shared/api/index.ts';

type Schemas = components['schemas'];

export type ExperimentSummary = Schemas['ExperimentSummary'];
export type ExperimentDetail = Schemas['ExperimentDetail'];
export type TaskWithVariants = Schemas['TaskWithVariants'];
export type TaskOut = Schemas['TaskOut'];
export type VariantOut = Schemas['VariantOut'];
export type TaskCreate = Schemas['TaskCreate'];
export type TaskUpdate = Schemas['TaskUpdate'];
export type VariantCreate = Schemas['VariantCreate'];
export type VariantUpdate = Schemas['VariantUpdate'];
export type ConditionOut = Schemas['ConditionOut'];
export type PathOut = Schemas['PathOut'];
export type PathSave = Schemas['PathSave'];
export type ActivityOut = Schemas['ActivityOut'];

const BASE = '/researcher';

export function listExperiments(signal?: AbortSignal): Promise<ExperimentSummary[]> {
  return apiRequest('GET', `${BASE}/experiments`, { signal });
}

export function createExperiment(name: string): Promise<ExperimentSummary> {
  return apiRequest('POST', `${BASE}/experiments`, { body: { name } });
}

export function readExperiment(
  experimentId: string,
  signal?: AbortSignal,
): Promise<ExperimentDetail> {
  return apiRequest('GET', `${BASE}/experiments/${experimentId}`, { signal });
}

export function renameExperiment(experimentId: string, name: string): Promise<ExperimentSummary> {
  return apiRequest('PATCH', `${BASE}/experiments/${experimentId}`, { body: { name } });
}

export function createTask(experimentId: string, body: TaskCreate): Promise<TaskOut> {
  return apiRequest('POST', `${BASE}/experiments/${experimentId}/tasks`, { body });
}

export function updateTask(taskId: string, body: TaskUpdate): Promise<TaskOut> {
  return apiRequest('PATCH', `${BASE}/tasks/${taskId}`, { body });
}

export function createVariant(taskId: string, body: VariantCreate): Promise<VariantOut> {
  return apiRequest('POST', `${BASE}/tasks/${taskId}/variants`, { body });
}

export function updateVariant(variantId: string, body: VariantUpdate): Promise<VariantOut> {
  return apiRequest('PATCH', `${BASE}/variants/${variantId}`, { body });
}
export function createPath(experimentId: string, name: string): Promise<PathOut> {
  return apiRequest('POST', `${BASE}/experiments/${experimentId}/paths`, { body: { name } });
}
export function savePath(pathId: string, body: PathSave): Promise<PathOut> {
  return apiRequest('PUT', `${BASE}/paths/${pathId}`, { body });
}
