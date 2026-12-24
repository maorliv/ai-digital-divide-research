import type { ComponentType } from 'react';

import { PlainTextVariantForm, type VariantFormProps } from './PlainTextVariantForm.tsx';

/** Form registry: one variant form per task type. A new task type adds an entry here. */
export const variantForms: Record<string, ComponentType<VariantFormProps>> = {
  plain_text: PlainTextVariantForm,
};
