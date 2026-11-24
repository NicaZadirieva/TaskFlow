import { TenantRole, User } from '@/entities/user.interface';

const mockUsers: User[] = [
	{
		id: 101,
		role: TenantRole.OWNER,
		name: 'Анна Демченко',
		email: 'anna@taskflow.io',
		isActive: true,
		hourlyRate: 1500,
		login: 'login'
	},
	{
		id: 203,
		role: TenantRole.CLIENT,
		name: 'Иван Петров',
		email: 'ivan.petrov@client-company.com',
		isActive: true,
		login: 'login'
		// hourlyRate отсутствует — клиенты не работают по часам
	},
	{
		id: 317,
		role: TenantRole.TEAM,
		name: 'Сергей Волков',
		email: 'sergey@taskflow.io',
		isActive: true,
		hourlyRate: 1200,
		login: 'login'
	}
];

export default async function changePasswordReqMock(
	user: User,
	new_password: string
) {
	return Promise.resolve();
}
