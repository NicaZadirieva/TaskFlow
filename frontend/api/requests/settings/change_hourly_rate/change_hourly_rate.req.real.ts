import { User } from '@/api/types/user.types';

export default function changeHourlyRateReqReal(
	user: User,
	hourly_rate: number
): { success: boolean; detail?: string } {
	throw new Error('Not implemented');
}
