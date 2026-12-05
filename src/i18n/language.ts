/** True for "sv", "sv-SE" and any other Swedish locale code. */
export const isSwedishLanguage = (language?: string | null): boolean =>
  (language ?? '').toLowerCase().startsWith('sv');
