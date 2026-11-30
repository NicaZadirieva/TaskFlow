import { Alert } from 'antd';
import Link from 'next/link';
import type { ProjectOvertimeWarning } from '@/api/requests/task/get_overtime_warnings/types';

/** Shows a single live project total with links restricted to its overtime tasks. */
export default function ProjectOvertimeNotification({
	warning,
	onOpen
}: {
	warning: ProjectOvertimeWarning;
	onOpen: () => void;
}) {
	return (
		<Alert
			type="warning"
			showIcon
			title="Переработки по проекту"
			description={
				<div>
					<Link
						href={`/tasks?view=list&ids=${warning.task_ids.join(',') || '0'}`}
						onClick={onOpen}
					>
						Проект «{warning.project_name}»
					</Link>
					<div>Переработка: {Number(warning.hours).toFixed(2)} ч</div>
					<div>Стоимость переработок: {Number(warning.cost).toFixed(2)} ₽</div>
				</div>
			}
		/>
	);
}
