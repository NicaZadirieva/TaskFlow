import { AddHoursRequest } from './types';

/** Simulate recording time when backend requests are disabled. */
export default async function addHoursMock(dto: AddHoursRequest): Promise<void> {
	void dto;
}
