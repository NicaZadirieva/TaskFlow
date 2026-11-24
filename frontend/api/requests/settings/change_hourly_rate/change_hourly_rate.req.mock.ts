import { User } from '@/entities/user.interface';

export default async function changeHourlyRateReqMock(
	user: User,
	hourly_rate: number
) {
	return Promise.resolve({ success: true });
}
