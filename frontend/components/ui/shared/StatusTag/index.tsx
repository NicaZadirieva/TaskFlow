import { Status } from '@/entities/task.interface';
import { Select, Tag } from 'antd';

const STATUS_META: Record<Status, { color: string; label: string }> = {
	OPEN: { color: 'blue', label: 'OPEN' },
	IN_PROGRESS: { color: 'orange', label: 'in progress' },
	DONE: { color: 'green', label: 'done' },
	BACKLOG: { color: 'yellow', label: 'BACKLOG' }
};

export default function StatusTag({
	status,
	onChange,
	disabled = false,
	loading = false
}: {
	status: Status;
	onChange?: (status: Status) => void;
	disabled?: boolean;
	loading?: boolean;
}) {
	if (onChange) {
		return (
			<Select
				aria-label="Изменить статус задачи"
				value={status}
				disabled={disabled}
				loading={loading}
				onChange={onChange}
				options={(Object.keys(STATUS_META) as Status[]).map((value) => ({
					value,
					label: (
						<Tag color={STATUS_META[value].color}>
							{STATUS_META[value].label}
						</Tag>
					)
				}))}
			/>
		);
	}
	return (
		<Tag color={STATUS_META[status].color}>{STATUS_META[status].label}</Tag>
	);
}
