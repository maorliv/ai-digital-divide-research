import type { VariantOut } from './api.ts';
import type { FieldError } from './errorMessages.ts';

export const OFFER_COUNT = 2;

/** Required offer fields, in the stable key form used by the server's `missing_fields`. */
export const OFFER_REQUIRED_KEYS = [
  'company',
  'plan_name',
  'advertised_price',
  'data_allowance',
  'tabs.plan_details',
] as const;

export interface OfferDraft {
  company: string;
  planName: string;
  advertisedPrice: string;
  dataAllowance: string;
  marketingText: string;
  planDetails: string;
  domesticBrowsing: string;
  clarifications: string;
  /** One country per line, exactly as typed. */
  countriesText: string;
}

export function emptyOffer(): OfferDraft {
  return {
    company: '',
    planName: '',
    advertisedPrice: '',
    dataAllowance: '',
    marketingText: '',
    planDetails: '',
    domesticBrowsing: '',
    clarifications: '',
    countriesText: '',
  };
}

/** Entries of the countries text: one per line. Blank lines are dropped, other text is kept as typed. */
export function parseCountries(text: string): string[] {
  return text.split(/\r?\n/).filter((line) => line.trim() !== '');
}

export function countCountries(text: string): number {
  return parseCountries(text).length;
}

/** Drafts of the two offers from a stored variant; absent offers are empty. */
export function offersFromVariant(variant?: VariantOut): OfferDraft[] {
  const stored = variant?.content.task_type === 'mobile_plan' ? variant.content.offers : [];
  return Array.from({ length: OFFER_COUNT }, (_, index) => {
    const offer = stored[index];
    if (!offer) {
      return emptyOffer();
    }
    return {
      company: offer.company,
      planName: offer.plan_name,
      advertisedPrice: offer.advertised_price,
      dataAllowance: offer.data_allowance,
      marketingText: offer.marketing_text,
      planDetails: offer.tabs?.plan_details ?? '',
      domesticBrowsing: offer.tabs?.domestic_browsing ?? '',
      clarifications: offer.tabs?.clarifications ?? '',
      countriesText: (offer.tabs?.countries ?? []).join('\n'),
    };
  });
}

export function offersToContent(offers: OfferDraft[]) {
  return {
    task_type: 'mobile_plan' as const,
    schema_version: 1 as const,
    offers: offers.map((offer) => ({
      company: offer.company,
      plan_name: offer.planName,
      advertised_price: offer.advertisedPrice,
      data_allowance: offer.dataAllowance,
      marketing_text: offer.marketingText,
      tabs: {
        plan_details: offer.planDetails,
        domestic_browsing: offer.domesticBrowsing,
        clarifications: offer.clarifications,
        countries: parseCountries(offer.countriesText),
      },
    })),
  };
}

/** Splits the errors of a failed save between the controls, by full path and not by last name. */
export function splitFieldErrors(errors: FieldError[], keys: readonly string[]) {
  const byKey = new Map<string, FieldError[]>();
  const unmatched: FieldError[] = [];
  for (const error of errors) {
    // The content union adds one segment that names no field: `content.<unknown_field>.offers.0`.
    const path = error.path.replace(/^content\.(?:[^.]+\.)?(?=offers\.)/, '');
    const key = keys.find((item) => path === item || path.startsWith(`${item}.`));
    if (key === undefined) {
      unmatched.push(error);
    } else {
      byKey.set(key, [...(byKey.get(key) ?? []), { ...error, field: key }]);
    }
  }
  return { byKey, unmatched };
}

/** Every required field key, used for a new variant before the server has reported anything. */
export function allRequiredKeys(): string[] {
  const keys = ['instructions', 'scenario'];
  for (let index = 0; index < OFFER_COUNT; index += 1) {
    for (const key of OFFER_REQUIRED_KEYS) {
      keys.push(`offers.${index}.${key}`);
    }
  }
  return keys;
}
