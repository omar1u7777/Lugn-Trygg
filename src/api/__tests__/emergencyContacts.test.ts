/** The emergency contacts API unwraps the response envelope and sends the list. */
const { apiMock } = vi.hoisted(() => ({ apiMock: { get: vi.fn(), put: vi.fn() } }));
vi.mock('../client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../client')>()),
  api: apiMock,
}));

import { getEmergencyContacts, saveEmergencyContacts } from '../emergencyContacts';

const contact = { id: 'c1', name: 'Anna', phone: '+46701234567', relation: '', notify: false };

describe('emergency contacts API', () => {
  it('reads the contacts out of the envelope', async () => {
    apiMock.get.mockResolvedValue({ data: { success: true, data: { contacts: [contact] } } });
    expect(await getEmergencyContacts()).toEqual([contact]);
    expect(apiMock.get).toHaveBeenCalledWith('/api/v1/users/emergency-contacts');
  });

  it('puts the whole list and returns what was stored', async () => {
    apiMock.put.mockResolvedValue({ data: { success: true, data: { contacts: [contact] } } });
    expect(await saveEmergencyContacts([contact])).toEqual([contact]);
    expect(apiMock.put).toHaveBeenCalledWith('/api/v1/users/emergency-contacts', { contacts: [contact] });
  });
});
