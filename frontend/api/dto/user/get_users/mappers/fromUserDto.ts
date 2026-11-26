import type UserDto from '../UserDto';
import type { User } from '@/entities/user.interface';

/** Converts a backend user into the frontend entity. */
export function fromUserDto(dto: UserDto): User {
	return {
		id: dto.id,
		name: dto.name,
		login: dto.login,
		email: dto.email,
		role: dto.role,
		isActive: dto.is_active,
		hourlyRate: dto.hourly_rate,
		qualificationLevel: dto.qualification_level
	};
}
