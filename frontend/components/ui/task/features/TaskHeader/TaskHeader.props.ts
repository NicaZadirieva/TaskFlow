import { GithubLabel } from '@/entities/githubLabel.interface';
import { Priority, Status } from '@/entities/task.interface';

export default interface TaskHeaderProps {
	id?: number;
	status: Status;
	onStatusChange?: (status: Status) => void;
	statusDisabled?: boolean;
	statusSaving?: boolean;
	priority: Priority;
	title: string;
	description?: string;
	tags?: GithubLabel[];
}
