import type { ComponentType } from 'react';

import { MobilePlanVariantForm } from './MobilePlanVariantForm.tsx';
import { PlainTextVariantForm, type VariantFormProps } from './PlainTextVariantForm.tsx';

/** Form registry: one variant form per task type. A new task type adds an entry here. */
export const variantForms: Record<string, ComponentType<VariantFormProps>> = {
  plain_text: PlainTextVariantForm,
  mobile_plan: MobilePlanVariantForm,
};
