'use client';

import { Status } from '@/entities/task.interface';
import { TenantRole } from '@/api/types/user.types';
import { useTaskFilters } from '@/hooks/useTaskFilters';
import MultipleFilterDropdown from '../../../features/MultipleFilterDropdown';
import { FilterOptionData } from '../../../features/MultipleFilterDropdown/MultipleFilterDropdownProps.props';

const STORAGE: FilterOptionData[] = [
	{ label: 'OPEN', value: 'OPEN', dotHexColor: 'blue' },
	{ label: 'IN_PROGRESS', value: 'IN_PROGRESS', dotHexColor: 'orange' },
	{ label: 'DONE', value: 'DONE', dotHexColor: 'green' },
	{ label: 'BACKLOG', value: 'BACKLOG', dotHexColor: 'yellow' }
];

export default function StatusTaskFilter({ role }: { role?: TenantRole }) {
	const { filters, setFilters } = useTaskFilters();

	return (
		<MultipleFilterDropdown
			storage={
				role === TenantRole.CLIENT
					? STORAGE.filter((option) => option.value !== 'BACKLOG')
					: STORAGE
			}
			optionsGroupName="Статус"
			widthInPx={150}
			value={filters.status}
			onChange={(vals) => setFilters({ status: (vals ?? []) as Status[] })}
		/>
	);
}
