'use client';

import { Button, Segmented, Select, Space } from 'antd';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useTaskFilters } from '@/hooks/useTaskFilters';
import { DEFAULT_FILTERS, TaskSortBy, TaskSortOrder } from '@/lib/taskFilters';

/** Controls the task presentation and URL-backed sorting without losing filters. */
export default function TaskListControls() {
	const router = useRouter();
	const pathname = usePathname();
	const searchParams = useSearchParams();
	const { filters, setFilters } = useTaskFilters();
	return (
		<Space wrap>
			<Segmented
				aria-label="Вид задач"
				value={searchParams.get('view') === 'list' ? 'list' : 'board'}
				options={[
					{ label: 'Доска', value: 'board' },
					{ label: 'Список', value: 'list' }
				]}
				onChange={(value) => {
					const params = new URLSearchParams(searchParams.toString());
					if (value === 'list') {
						params.set('view', 'list');
					} else {
						params.delete('view');
					}
					const query = params.toString();
					router.push(query ? `${pathname}?${query}` : pathname, {
						scroll: false
					});
				}}
			/>
			<Select<TaskSortBy>
				aria-label="Поле сортировки"
				value={filters.sort_by}
				options={[
					{ value: 'created_at', label: 'По дате создания' },
					{ value: 'due_date', label: 'По сроку' },
					{ value: 'priority', label: 'По приоритету' }
				]}
				onChange={(sort_by) => setFilters({ sort_by })}
			/>
			<Select<TaskSortOrder>
				aria-label="Направление сортировки"
				value={filters.sort_order}
				options={[
					{ value: 'asc', label: 'По возрастанию' },
					{ value: 'desc', label: 'По убыванию' }
				]}
				onChange={(sort_order) => setFilters({ sort_order })}
			/>
			<Button onClick={() => setFilters(DEFAULT_FILTERS)}>
				Сбросить фильтры
			</Button>
		</Space>
	);
}
