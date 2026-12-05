/**
 * A phone number in international form (+46701234567), or null.
 * The same rule as the backend (Backend/src/utils/emergency_contacts.py):
 * spaces, dashes, dots and brackets are dropped, 00 becomes +, and a leading
 * 0 is a Swedish number.
 */
export const normalizePhone = (input: string): string | null => {
  let phone = input.replace(/[\s\-().]/g, '');
  if (phone.startsWith('00')) phone = `+${phone.slice(2)}`;
  else if (phone.startsWith('0')) phone = `+46${phone.slice(1)}`;
  return /^\+[1-9]\d{7,14}$/.test(phone) ? phone : null;
};
