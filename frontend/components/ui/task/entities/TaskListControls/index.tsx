'use client';

import { Button, Input, Pagination, Segmented, Select } from 'antd';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useTaskFilters } from '@/hooks/useTaskFilters';
import { DEFAULT_FILTERS, TaskSortBy, TaskSortOrder } from '@/lib/taskFilters';
import styles from './TaskListControls.module.css';

/** Controls URL-backed search, pagination, sorting and task presentation. */
export default function TaskListControls({ total = 0 }: { total?: number }) {
	const router = useRouter();
	const pathname = usePathname();
	const searchParams = useSearchParams();
	const { filters, setFilters } = useTaskFilters();
	return (
		<div className={styles.controls}>
			<div className={styles.navigation}>
				{filters.ids === undefined && (
					<Input.Search
						className={styles.search}
						key={filters.q}
						aria-label="Поиск задач"
						placeholder="Название или описание"
						defaultValue={filters.q}
						allowClear
						onSearch={(q) => setFilters({ q: q.trim() })}
					/>
				)}
				<Pagination
					current={Math.floor(filters.offset / filters.limit) + 1}
					pageSize={filters.limit}
					total={total}
					showSizeChanger
					pageSizeOptions={[10, 20, 50, 100]}
					onChange={(page, limit) =>
						setFilters({
							limit,
							offset: limit === filters.limit ? (page - 1) * limit : 0
						})
					}
				/>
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
			</div>
			<div className={styles.sorting}>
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
				<Button
					onClick={() => setFilters({ ...DEFAULT_FILTERS, ids: undefined })}
				>
					{filters.ids === undefined ? 'Сбросить фильтры' : 'Все задачи'}
				</Button>
			</div>
		</div>
	);
}
