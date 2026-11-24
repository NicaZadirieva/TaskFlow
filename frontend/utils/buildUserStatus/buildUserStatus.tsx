import { Badge } from 'antd';
import { User } from '../../entities/user.interface';

// TODO: проверить может лучше в component/shared
export const buildUserStatus = (record: User) =>
	record.isActive ? (
		<Badge status="success" text="Активен" />
	) : (
		<Badge status="error" text="Не активен" />
	);
