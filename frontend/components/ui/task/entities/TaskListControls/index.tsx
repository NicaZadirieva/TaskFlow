'use client';

import {
	Button,
	ConfigProvider,
	Input,
	Pagination,
	Segmented,
	Select
} from 'antd';
import type { ReactNode } from 'react';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useTaskFilters } from '@/hooks/useTaskFilters';
import { DEFAULT_FILTERS, TaskSortBy, TaskSortOrder } from '@/lib/taskFilters';
import styles from './TaskListControls.module.css';
import cn from 'classnames';
import icons from '../../filter-icons.module.css';
import SkeletonSlot from '@/components/ui/shared/SkeletonSlot';

/** Controls URL-backed search, pagination, sorting and task presentation. */
export default function TaskListControls({
	total = 0,
	children,
	className,
	variant = 'all',
	headerActions,
	loading = false
}: {
	total?: number;
	children?: ReactNode;
	className?: string;
	variant?: 'all' | 'header' | 'filters';
	headerActions?: ReactNode;
	loading?: boolean;
}) {
	const router = useRouter();
	const pathname = usePathname();
	const searchParams = useSearchParams();
	const { filters, setFilters } = useTaskFilters();
	const pagination = (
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
	);
	const navigation = (
		<div className={styles.navigation}>
			{filters.ids === undefined && (
				<SkeletonSlot loading={loading} kind="input">
					<Input.Search
						data-name="Search"
						className={styles.search}
						key={filters.q}
						aria-label="Поиск задач"
						placeholder="Название или описание"
						defaultValue={filters.q}
						allowClear
						onSearch={(q) => setFilters({ q: q.trim() })}
					/>
				</SkeletonSlot>
			)}
			<SkeletonSlot loading={loading} kind="segmented">
				<Segmented
					data-name="Segmented"
					className={styles.viewSwitch}
					aria-label="Вид задач"
					value={['list', 'drag'].includes(searchParams.get('view') ?? '') ? searchParams.get('view')! : 'board'}
					options={[
						{ label: 'Доска', value: 'board', icon: <span className={cn(styles.viewIcon, styles.boardIcon)} aria-hidden="true" /> },
						{ label: 'Список', value: 'list', icon: <span className={cn(styles.viewIcon, styles.listIcon)} aria-hidden="true" /> },
						{ label: 'Drag & Drop', value: 'drag', icon: <span className={cn(styles.viewIcon, styles.dragIcon)} aria-hidden="true" /> }
					]}
					onChange={(value) => {
						const params = new URLSearchParams(searchParams.toString());
						if (value === 'list' || value === 'drag') {
							params.set('view', value);
						} else {
							params.delete('view');
						}
						const query = params.toString();
						router.push(query ? `${pathname}?${query}` : pathname, { scroll: false });
					}}
				/>
			</SkeletonSlot>
		</div>
	);
	return (
		<ConfigProvider>
			<div className={cn(styles.controls, className)}>
				{variant !== 'filters' && (
					<div className={styles.headerRow} aria-busy={loading} aria-label={loading ? 'Загрузка шапки задач' : undefined} role={loading ? 'status' : undefined}>
						{navigation}
						<div className={styles.headerActions}>
							<SkeletonSlot loading={loading}>{headerActions}</SkeletonSlot>
							<div className={styles.pagination} data-name="Pagination"><SkeletonSlot loading={loading} kind="pagination">{pagination}</SkeletonSlot></div>
						</div>
					</div>
				)}
				{variant !== 'header' && (
					<div className={styles.sorting}>
						{children}
						<SkeletonSlot loading={loading}><Select<TaskSortBy>
							suffixIcon={<span className={icons.arrow} aria-hidden="true" />}
							aria-label="Поле сортировки"
							value={filters.sort_by}
							options={[
								{ value: 'created_at', label: 'По дате создания' },
								{ value: 'due_date', label: 'По сроку' },
								{ value: 'priority', label: 'По приоритету' }
							]}
							onChange={(sort_by) => setFilters({ sort_by })}
						/></SkeletonSlot>
						<SkeletonSlot loading={loading}><Select<TaskSortOrder>
							suffixIcon={<span className={icons.arrow} aria-hidden="true" />}
							aria-label="Направление сортировки"
							value={filters.sort_order}
							options={[
								{ value: 'asc', label: 'По возрастанию' },
								{ value: 'desc', label: 'По убыванию' }
							]}
							onChange={(sort_order) => setFilters({ sort_order })}
						/></SkeletonSlot>
						<SkeletonSlot loading={loading}><Button
							icon={<span className={icons.reset} aria-hidden="true" />}
							onClick={() => setFilters({ ...DEFAULT_FILTERS, ids: undefined })}
						>
							{filters.ids === undefined ? 'Сбросить фильтры' : 'Все задачи'}
						</Button></SkeletonSlot>
					</div>
				)}
			</div>
		</ConfigProvider>
	);
}
