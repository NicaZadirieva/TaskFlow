'use client';

import { Button, Flex, Select } from 'antd';
import { useRouter } from 'next/navigation';
import { useState } from 'react';

/** Selects a project and navigates to its analytics URL. */
export default function ProjectPicker({
	projects,
	projectId
}: {
	projects: { id: number; name: string }[];
	projectId?: number;
}) {
	const router = useRouter();
	const [selectedId, setSelectedId] = useState(projectId);
	return (
		<Flex gap="small" wrap align="center">
			<Select
				aria-label="Проект"
				placeholder="Выберите проект"
				value={selectedId}
				onChange={setSelectedId}
				showSearch={{ optionFilterProp: 'label' }}
				popupMatchSelectWidth={false}
				options={projects.map((project) => ({
					value: project.id,
					label: project.name
				}))}
				/**Fix positioning of select parent element. Need to hide useless white block in the bottom */
				getPopupContainer={(triggerNode) => triggerNode.parentElement!}
			/>
			<Button
				type="primary"
				disabled={!selectedId}
				onClick={() => router.push(`/?project_id=${selectedId}`)}
			>
				Показать аналитику
			</Button>
		</Flex>
	);
}
