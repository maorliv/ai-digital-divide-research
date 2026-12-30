// @vitest-environment jsdom
import { cleanup, render } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { MessageText } from './MessageText.tsx';
import { messageCatalog, stateLabels, type CatalogClass } from './messages.he.ts';

afterEach(cleanup);

const classes = Object.keys(messageCatalog) as CatalogClass[];

describe('Hebrew message catalog (FT-5)', () => {
  it('has one non-empty Hebrew entry per message class', () => {
    expect(classes.length).toBeGreaterThanOrEqual(15);
    for (const messageClass of classes) {
      expect(messageCatalog[messageClass], messageClass).toMatch(/[\u0590-\u05FF]/);
    }
  });

  it('exposes the class as data-message-class for every entry', () => {
    for (const messageClass of classes) {
      const { container, unmount } = render(
        <MessageText messageClass={messageClass} time="12:31" />,
      );
      const element = container.querySelector(`[data-message-class="${messageClass}"]`);
      expect(element, messageClass).not.toBeNull();
      expect(element?.textContent).toBe(messageCatalog[messageClass].replace('{time}', '12:31'));
      unmount();
    }
  });

  it('MC-6 conveys the read time and the failed refresh, and a retry', () => {
    const { container } = render(<MessageText messageClass="MC-6" time="12:31:40" />);
    const text = container.textContent ?? '';
    expect(text).toContain('12:31:40');
    expect(text).toContain('הרענון האחרון נכשל');
    expect(text).toContain('לנסות שוב');
    expect(text).not.toContain('{time}');
  });

  it('MC-13 names a read problem and does not blame the participant activity', () => {
    expect(messageCatalog['MC-13']).toContain('בעיית קריאה');
    expect(messageCatalog['MC-13']).toContain('ואינה תקלה שנרשמה בפעילות המשתתף');
  });

  it('MC-8 and MC-19 state an unknown or incomplete result, not a status', () => {
    expect(messageCatalog['MC-8']).toContain('מצב לא ידוע');
    expect(messageCatalog['MC-19']).toContain('לא דיווח על השלמת ההשתתפות');
  });

  it('MC-9 says the number is not a measure of progress', () => {
    expect(messageCatalog['MC-9']).toContain('אינו מדד להתקדמות');
  });

  it('MC-22 states partial coverage and carries no number', () => {
    expect(messageCatalog['MC-22']).toContain('הכיסוי חלקי');
    expect(messageCatalog['MC-22']).not.toMatch(/\d/);
  });

  it('MC-20 restricts the view to synthetic demonstrations and real participants', () => {
    expect(messageCatalog['MC-20']).toContain('הדגמות סינתטיות בלבד');
    expect(messageCatalog['MC-20']).toContain('אסור להשתמש בה עם משתתפים אמיתיים');
  });

  it('uses one distinct label per state', () => {
    const labels = Object.values(stateLabels);
    expect(new Set(labels).size).toBe(labels.length);
  });
});
