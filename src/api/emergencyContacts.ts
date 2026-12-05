import { api, unwrapApiResponse } from './client';
import { API_ENDPOINTS } from './constants';

/** As the backend stores it (Backend/src/utils/emergency_contacts.py). */
export interface EmergencyContact {
  id?: string;
  name: string;
  /** International form, e.g. +46701234567. */
  phone: string;
  relation: string;
  /** Text this contact automatically when the app detects an acute crisis. */
  notify: boolean;
}

export const MAX_EMERGENCY_CONTACTS = 3;

export async function getEmergencyContacts(): Promise<EmergencyContact[]> {
  const response = await api.get(API_ENDPOINTS.USERS.EMERGENCY_CONTACTS);
  return unwrapApiResponse<{ contacts: EmergencyContact[] }>(response.data).contacts ?? [];
}

export async function saveEmergencyContacts(contacts: EmergencyContact[]): Promise<EmergencyContact[]> {
  const response = await api.put(API_ENDPOINTS.USERS.EMERGENCY_CONTACTS, { contacts });
  return unwrapApiResponse<{ contacts: EmergencyContact[] }>(response.data).contacts ?? [];
}
