import type { User } from '@/entities/user.interface';

export interface TaskCreatorProps {
	tagsOptions: { value: string; label: string }[];
	initialUsers?: User[];
	projectOptions: { value: number; label: string }[];
	fixedProjectId?: number;
	canAssign?: boolean;
	onCreated?: () => void;
	onCancel?: () => void;
}
