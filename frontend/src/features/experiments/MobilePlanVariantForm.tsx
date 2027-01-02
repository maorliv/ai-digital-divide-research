import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Divider from '@mui/material/Divider';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { useRef, useState, type FormEvent } from 'react';
import { createVariant, updateVariant } from './api.ts';
import { FormField } from './FormField.tsx';
import { nestedSurfaceSx } from './surfaces.ts';
import {
  OFFER_COUNT,
  allRequiredKeys,
  countCountries,
  emptyOffer,
  offersFromVariant,
  offersToContent,
  splitFieldErrors,
  type OfferDraft,
} from './mobilePlanModel.ts';
import type { VariantFormProps } from './PlainTextVariantForm.tsx';
import { useFocusOnFreeze } from './useFocusOnFreeze.ts';
import { useSave } from './useSave.ts';
import { useSavedBaseline } from './useUnsavedChangesGuard.ts';

type OfferTextKey = keyof OfferDraft;

const OFFER_FIELDS: { key: OfferTextKey; serverKey: string; label: string; multiline?: boolean }[] =
  [
    { key: 'company', serverKey: 'company', label: 'חברה' },
    { key: 'planName', serverKey: 'plan_name', label: 'שם החבילה' },
    { key: 'advertisedPrice', serverKey: 'advertised_price', label: 'מחיר מפורסם' },
    { key: 'dataAllowance', serverKey: 'data_allowance', label: 'נפח גלישה' },
    { key: 'marketingText', serverKey: 'marketing_text', label: 'טקסט שיווקי', multiline: true },
  ];

const TAB_FIELDS: { key: OfferTextKey; serverKey: string; label: string }[] = [
  { key: 'planDetails', serverKey: 'tabs.plan_details', label: 'לשונית: פרטי החבילה' },
  { key: 'domesticBrowsing', serverKey: 'tabs.domestic_browsing', label: 'לשונית: גלישה בארץ' },
  { key: 'clarifications', serverKey: 'tabs.clarifications', label: 'לשונית: הבהרות' },
];

/** Keys of all controls, in the form of the server's locations and `missing_fields`. */
const CONTROL_KEYS = [
  'name',
  'instructions',
  'scenario',
  ...Array.from({ length: OFFER_COUNT }, (_, index) =>
    [...OFFER_FIELDS, ...TAB_FIELDS, { serverKey: 'tabs.countries' }].map(
      (field) => `offers.${index}.${field.serverKey}`,
    ),
  ).flat(),
];

/** Variant form of the `mobile_plan` task type: two offers, each with five fields and a details group. */
export function MobilePlanVariantForm({ taskId, variant, readOnly, onSaved }: VariantFormProps) {
  const [name, setName] = useState(variant?.name ?? '');
  const [instructions, setInstructions] = useState(variant?.instructions ?? '');
  const [scenario, setScenario] = useState(variant?.scenario ?? '');
  const [offers, setOffers] = useState<OfferDraft[]>(() => offersFromVariant(variant));
  // Missing fields as last reported by the server. An incomplete variant is a draft, not an error.
  const [savedMissing, setSavedMissing] = useState<string[] | null>(null);
  const save = useSave();
  const formRef = useRef<HTMLFormElement>(null);
  const signature = JSON.stringify([name, instructions, scenario, offers]);
  const baseline = useSavedBaseline(signature);
  useFocusOnFreeze(readOnly, formRef);
  const missing = new Set(savedMissing ?? (variant ? variant.missing_fields : allRequiredKeys()));

  const empty =
    name === '' &&
    instructions === '' &&
    scenario === '' &&
    offers.every((offer) => Object.values(offer).every((value) => value === ''));
  // A read-only creation form is kept only to show text entered before the freeze.
  if (!variant && readOnly && empty && !save.message) {
    return null;
  }

  function setOfferField(index: number, key: OfferTextKey, value: string) {
    setOffers((current) =>
      current.map((offer, position) => (position === index ? { ...offer, [key]: value } : offer)),
    );
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const submitted = signature;
    const body = { name, instructions, scenario, content: offersToContent(offers) };
    void save.run(
      async () => {
        const saved = await (variant
          ? updateVariant(variant.id, body)
          : createVariant(taskId, body));
        setSavedMissing(saved.missing_fields);
        return saved;
      },
      () => {
        if (variant) {
          baseline.markSaved(submitted);
        } else {
          setName('');
          setInstructions('');
          setScenario('');
          setOffers(Array.from({ length: OFFER_COUNT }, emptyOffer));
          setSavedMissing(null);
        }
        onSaved();
      },
    );
  }

  const errors = splitFieldErrors(save.fieldErrors, CONTROL_KEYS);
  const control = (key: string) => ({
    name: key,
    readOnly,
    fieldErrors: errors.byKey.get(key) ?? [],
    missing: missing.has(key),
  });
  const form = (
    <Stack component="form" ref={formRef} tabIndex={-1} spacing={3} onSubmit={handleSubmit}>
      <FormField label="שם הגרסה" value={name} onChange={setName} {...control('name')} />
      <FormField
        label="הוראות"
        value={instructions}
        onChange={setInstructions}
        multiline
        {...control('instructions')}
      />
      <FormField
        label="תרחיש"
        value={scenario}
        onChange={setScenario}
        multiline
        {...control('scenario')}
      />
      <Typography>סדר ההצעות כאן הוא הסדר שבו המשתתפים רואים אותן: הצעה 1 מוצגת ראשונה.</Typography>
      {offers.map((offer, index) => (
        <Paper
          key={index}
          component="fieldset"
          variant="outlined"
          sx={{ p: { xs: 2, sm: 3 }, m: 0, minInlineSize: 0, boxShadow: 'none' }}
        >
          <Typography variant="subtitle1" component="legend" sx={{ px: 1, fontWeight: 700 }}>
            {`הצעה ${index + 1}`}
          </Typography>
          <Stack spacing={2} sx={{ mt: 1 }}>
            {/* Short fields sit two per row on wide screens. The reading order is unchanged. */}
            <Box
              sx={{
                display: 'grid',
                gap: 2,
                gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' },
              }}
            >
              {OFFER_FIELDS.map((field) => (
                <Box key={field.key} sx={field.multiline ? { gridColumn: '1 / -1' } : undefined}>
                  <FormField
                    label={`${field.label} (הצעה ${index + 1})`}
                    value={offer[field.key]}
                    onChange={(value) => setOfferField(index, field.key, value)}
                    multiline={field.multiline}
                    {...control(`offers.${index}.${field.serverKey}`)}
                  />
                </Box>
              ))}
            </Box>
            <Divider />
            <Typography variant="subtitle2" component="h4">
              {`פרטים נוספים (הצעה ${index + 1})`}
            </Typography>
            {TAB_FIELDS.map((field) => (
              <FormField
                key={field.key}
                label={`${field.label} (הצעה ${index + 1})`}
                value={offer[field.key]}
                onChange={(value) => setOfferField(index, field.key, value)}
                multiline
                {...control(`offers.${index}.${field.serverKey}`)}
              />
            ))}
            <FormField
              label={`מדינות, מדינה אחת בכל שורה (הצעה ${index + 1})`}
              value={offer.countriesText}
              onChange={(value) => setOfferField(index, 'countriesText', value)}
              multiline
              hint={`מספר המדינות: ${countCountries(offer.countriesText)}`}
              {...control(`offers.${index}.tabs.countries`)}
            />
          </Stack>
        </Paper>
      ))}
      {save.message && <Alert severity="error">{save.message}</Alert>}
      {errors.unmatched.length > 0 && (
        <Alert severity="error">{errors.unmatched.map((item) => item.message).join(' ')}</Alert>
      )}
      {!readOnly && (
        <Button
          type="submit"
          variant="contained"
          disabled={save.pending}
          sx={{ alignSelf: 'start' }}
        >
          {variant ? 'שמירת הגרסה' : 'הוספת גרסה'}
        </Button>
      )}
    </Stack>
  );
  if (variant) {
    return form;
  }
  return (
    <Paper variant="outlined" sx={nestedSurfaceSx}>
      <Stack spacing={2}>
        <Typography variant="subtitle1" component="h4">
          גרסה חדשה
        </Typography>
        {form}
      </Stack>
    </Paper>
  );
}
