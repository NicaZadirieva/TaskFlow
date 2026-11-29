'use client';

import { useState } from 'react';
import {
	Alert,
	Button,
	Input,
	InputNumber,
	Modal,
	Radio,
	Space,
	Typography
} from 'antd';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type {
	ProjectQualificationCoefficient,
	ProjectQualificationSettings
} from '@/api/types/project-qualification.types';
import getProjectQualificationSettings from '@/api/requests/project/get_qualification_settings/client/req';
import saveProjectQualificationSettings from '@/api/requests/project/save_qualification_settings/client/req';
import useQualificationEnabled from '@/hooks/useQualificationEnabled';

type DraftCoefficient = Omit<ProjectQualificationCoefficient, 'coefficient'> & {
	coefficient: number | null;
};

/** Edit the calculation mode and coefficients shared by a project's tasks. */
export default function ProjectQualificationEditor({
	projectId
}: {
	projectId: number;
}) {
	const enabled = useQualificationEnabled();
	const queryClient = useQueryClient();
	const queryKey = ['project-qualification-settings', projectId];
	const settings = useQuery({
		queryKey,
		queryFn: () => getProjectQualificationSettings(projectId),
		enabled
	});
	const [open, setOpen] = useState(false);
	const [mode, setMode] =
		useState<ProjectQualificationSettings['mode']>('standard');
	const [rows, setRows] = useState<DraftCoefficient[]>([]);
	const save = useMutation({
		mutationFn: (values: ProjectQualificationSettings) =>
			saveProjectQualificationSettings(projectId, values),
		onSuccess: (_, values) => {
			queryClient.setQueryData(queryKey, values);
			setOpen(false);
		}
	});
	const entries = rows.flatMap(({ role, level, coefficient }) =>
		role.trim() && coefficient != null && coefficient >= 0 && coefficient <= 1
			? [{ role: role.trim(), level, coefficient }]
			: []
	);
	const duplicate =
		new Set(entries.map(({ role, level }) => JSON.stringify([role, level])))
			.size !== entries.length;

	const updateRow = (index: number, changes: Partial<DraftCoefficient>) => {
		setRows((current) =>
			current.map((row, position) =>
				position === index ? { ...row, ...changes } : row
			)
		);
	};
	if (!enabled) {
		return null;
	}
	if (settings.isError && !settings.data) {
		return (
			<Button onClick={() => void settings.refetch()}>
				Повторить загрузку настроек автоподбора
			</Button>
		);
	}

	return (
		<>
			<Button
				disabled={!settings.data}
				loading={settings.isLoading}
				onClick={() => {
					save.reset();
					setMode(settings.data?.mode ?? 'standard');
					setRows(settings.data?.coefficients ?? []);
					setOpen(true);
				}}
			>
				Настройки автоподбора
			</Button>
			<Modal
				title="Автоподбор исполнителей в проекте"
				open={open}
				onCancel={() => setOpen(false)}
				onOk={() =>
					save.mutate({
						mode,
						coefficients:
							mode === 'standard'
								? (settings.data?.coefficients ?? [])
								: entries
					})
				}
				okText="Сохранить"
				cancelText="Отмена"
				confirmLoading={save.isPending}
				cancelButtonProps={{ disabled: save.isPending }}
				closable={!save.isPending}
				keyboard={!save.isPending}
				mask={{ closable: !save.isPending }}
				okButtonProps={{
					disabled:
						mode === 'coefficients' &&
						(duplicate || entries.length !== rows.length)
				}}
			>
				<Space orientation="vertical">
					<Radio.Group
						aria-label="Способ расчёта"
						value={mode}
						disabled={save.isPending}
						onChange={(event) => setMode(event.target.value)}
					>
						<Radio value="standard">Стандартный расчёт</Radio>
						<Radio value="coefficients">По коэффициентам</Radio>
					</Radio.Group>
					{save.isError && <Alert type="error" title={save.error.message} />}
					{mode === 'coefficients' && (
						<Space orientation="vertical">
							<Typography.Text>
								Укажите роль из ставок проекта, уровень от 1 до 5 и коэффициент
								от 0 до 1. Для остальных сочетаний действует стандартная оценка.
							</Typography.Text>
							{rows.map((row, index) => (
								<Space key={index} wrap>
									<Input
										aria-label={`Роль для коэффициента ${index + 1}`}
										placeholder="Роль в проекте"
										maxLength={15}
										value={row.role}
										onChange={(event) =>
											updateRow(index, { role: event.target.value })
										}
									/>
									<label>
										Уровень{' '}
										<InputNumber
											aria-label={`Уровень для коэффициента ${index + 1}`}
											min={1}
											max={5}
											precision={0}
											value={row.level}
											onChange={(level) =>
												updateRow(index, { level: level ?? 1 })
											}
										/>
									</label>
									<label>
										Коэффициент{' '}
										<InputNumber
											aria-label={`Коэффициент ${index + 1}`}
											min={0}
											max={1}
											precision={3}
											step={0.1}
											value={row.coefficient}
											onChange={(coefficient) =>
												updateRow(index, { coefficient })
											}
										/>
									</label>
									<Button
										onClick={() =>
											setRows(rows.filter((_, position) => position !== index))
										}
									>
										Удалить строку {index + 1}
									</Button>
								</Space>
							))}
							{duplicate && (
								<Typography.Text type="danger">
									Для каждой пары роли и уровня нужна одна строка.
								</Typography.Text>
							)}
							<Button
								onClick={() =>
									setRows([...rows, { role: '', level: 1, coefficient: null }])
								}
							>
								Добавить коэффициент
							</Button>
						</Space>
					)}
				</Space>
			</Modal>
		</>
	);
}
