import { fromUserDto } from '@/api/dto/user/get_users/mappers/fromUserDto';
import isMockEnabled from '@/utils/isMockEnabled';

import getUsersReqMock from '../get_users.req.mock';
import { getUsersServerReq } from './get_users.req.real';

export default async function getServerUsersReq() {
	const data = await (isMockEnabled()
		? getUsersReqMock()
		: getUsersServerReq());
	return { ...data, users: data.users.map(fromUserDto) };
}
