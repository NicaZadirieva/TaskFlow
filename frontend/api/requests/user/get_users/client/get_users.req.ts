import { fromUserDto } from '@/api/dto/user/get_users/mappers/fromUserDto';
import isMockEnabled from '@/utils/isMockEnabled';
import getUsersReqMock from '../get_users.req.mock';
import { getUsersClient } from './get_users.req.real';

export default async function getClientUsersReq() {
	const data = await (isMockEnabled() ? getUsersReqMock() : getUsersClient());
	return { ...data, users: data.users.map(fromUserDto) };
}
