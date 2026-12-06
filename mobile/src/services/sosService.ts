import { Coordinate, SosResponse, SosTestRequest } from '../types/api';
import { EmergencyContact } from '../types/emergency';
import { apiClient } from './apiClient';

export interface SosPreviewData {
  coordinates: Coordinate;
  locationAddress: string;
  recipients: EmergencyContact[];
  testMode: boolean;
  messageText: string;
  batteryLevel: number;
}

class SosService {
  private contacts: EmergencyContact[] = [
    {
      id: 'contact_1',
      name: 'Ma (Primary Guardian)',
      relation: 'Family',
      phone: '+91 98300 12345',
      isPrimary: true,
    },
    {
      id: 'contact_2',
      name: 'Ananya Roy',
      relation: 'Close Friend',
      phone: '+91 98311 67890',
      isPrimary: false,
    },
    {
      id: 'contact_3',
      name: 'Riya Sen',
      relation: 'Hostel Mate',
      phone: '+91 98304 55112',
      isPrimary: false,
    },
  ];

  public getEmergencyContacts(): EmergencyContact[] {
    return [...this.contacts];
  }

  public addEmergencyContact(contact: Omit<EmergencyContact, 'id'>): EmergencyContact[] {
    const newContact: EmergencyContact = {
      ...contact,
      id: `contact_${Date.now()}`,
    };
    this.contacts = [...this.contacts, newContact];
    return this.getEmergencyContacts();
  }

  public buildPreview(
    currentCoord: Coordinate,
    locationName: string,
    testMode: boolean = true
  ): SosPreviewData {
    const contacts = this.getEmergencyContacts();
    const messageText = testMode
      ? `[TEST DEMO] PathPilot Alert: Test SOS preview from ${locationName} [WGS84: ${currentCoord[1].toFixed(5)}, ${currentCoord[0].toFixed(5)}]. No real emergency dispatch.`
      : `EMERGENCY SHARE via PathPilot: Urgent assistance requested near ${locationName}. Location: https://maps.google.com/?q=${currentCoord[1]},${currentCoord[0]}`;

    return {
      coordinates: currentCoord,
      locationAddress: locationName,
      recipients: contacts,
      testMode,
      messageText,
      batteryLevel: 84,
    };
  }

  public async executeSos(preview: SosPreviewData): Promise<SosResponse> {
    const payload: SosTestRequest = {
      origin_coordinates: preview.coordinates,
      recipients: preview.recipients.map((c) => c.phone),
      battery_level: preview.batteryLevel,
      note: preview.messageText,
    };

    if (preview.testMode) {
      return await apiClient.triggerSosTest(payload);
    }
    return await apiClient.shareSos(payload);
  }
}

export const sosService = new SosService();
