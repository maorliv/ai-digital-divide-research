import { describe, expect, it } from 'vitest';
import { countCountries, offersToContent, emptyOffer, parseCountries } from './mobilePlanModel.ts';

describe('countries parser', () => {
  it('splits one entry per line and drops blank lines only', () => {
    expect(parseCountries('צרפת\n\n  \n איטליה \r\nספרד')).toEqual(['צרפת', ' איטליה ', 'ספרד']);
  });

  it('counts the entries', () => {
    expect(countCountries('')).toBe(0);
    expect(countCountries('א\n\nב\n')).toBe(2);
  });

  it('sends parsed countries and all other text as entered', () => {
    const offer = { ...emptyOffer(), company: ' חברה ', countriesText: 'א\n\nב' };
    const content = offersToContent([offer]);
    expect(content.offers[0].company).toBe(' חברה ');
    expect(content.offers[0].tabs.countries).toEqual(['א', 'ב']);
  });
});
