import { registerErrorMessages } from '../../shared/api/index.ts';

/** Hebrew message per `detail.code` of the runtime routes. No message names an internal id. */
export const runtimeCodeMessages: Record<string, string> = {
  unknown_code: 'הקוד לא נמצא. יש לבדוק את הקוד ולנסות שוב.',
  no_path_assigned: 'עדיין לא הוגדרו עבורך פעילויות. יש לפנות לצוות המחקר.',
  invalid_credential: 'הכניסה אינה בתוקף עוד. יש להזין את הקוד מחדש.',
};

registerErrorMessages(runtimeCodeMessages);
