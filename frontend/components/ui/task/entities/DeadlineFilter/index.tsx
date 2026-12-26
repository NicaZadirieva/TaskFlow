'use client';

import styles from './index.module.css';
import { useTaskFilters } from '@/hooks/useTaskFilters';
import type { TaskDeadline } from '@/lib/taskFilters';

import { Select } from 'antd';
import icons from '../../filter-icons.module.css';

const deadlineOptions: { value: TaskDeadline; label: string }[] = [
	{ value: 'overdue', label: 'Просрочено' },
	{ value: 'today', label: 'Остался 1 день' },
	{ value: 'this_week', label: 'Через 2–4 дня' },
	{ value: 'next_week', label: 'Более чем через неделю' },
	{ value: 'done', label: 'Сдано' }
];

export default function DeadlineFilter() {
	const { filters, setFilters } = useTaskFilters();

	return (
		<Select<TaskDeadline[]>
			suffixIcon={<span className={icons.arrow} aria-hidden="true" />}
			mode="multiple"
			allowClear
			placeholder="Дедлайн"
			options={deadlineOptions}
			value={filters.deadline}
			onChange={(vals) => setFilters({ deadline: vals ?? [] })}
			className={styles.select}
			maxTagCount="responsive"
			showSearch={false}
		/>
	);
}
