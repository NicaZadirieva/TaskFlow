'use client';

import { useTaskFormDraft } from '@/hooks/useTaskFormDraft';
import { Task } from '@/entities/task.interface';
import RequestError from '@/api/utils/error';
import uploadTaskImage from '@/api/requests/task/upload_image/client/req';
import createTaskReq from '@/api/requests/task/create/client/create.req';
import { toCreateTaskRequest } from '@/api/dto/task/create/mapper/toCreateTaskRequest';
import { getFormErrorMessage } from '@/utils/getFormErrorMessage';
import { NewTask, TaskWithoutCreatedBy } from '@/utils/types';
import { UploadOutlined } from '@ant-design/icons';
import {
	Alert,
	Button,
	Card,
	DatePicker,
	Divider,
	Form,
	Input,
	InputNumber,
	Segmented,
	Select,
	Space,
	Typography,
	Upload
} from 'antd';
import dayjs from 'dayjs';
import {
	useCallback,
	useEffect,
	useEffectEvent,
	useRef,
	useState
} from 'react';
import { Controller, useForm, useWatch } from 'react-hook-form';
import EditTaskFormProps from './EditTaskForm.props';
import EditTaskFormData from './EditTaskFormData.interface';
import styles from './index.module.css';

const { Title, Text } = Typography;
const { TextArea } = Input;

const STATUS_OPTIONS = [
	{ value: 'BACKLOG', label: 'Бэклог' },
	{ value: 'OPEN', label: 'К выполнению' },
	{ value: 'IN_PROGRESS', label: 'В работе' },
	{ value: 'DONE', label: 'Завершена' }
];

const PRIORITY_OPTIONS = [
	{ value: 'low', label: 'Низкий' },
	{ value: 'medium', label: 'Средний' },
	{ value: 'high', label: 'Высокий' }
];

function getInitialDueDate(dueDate?: Date): Date | null {
	if (!dueDate || dueDate.getTime() === 0) {
		return null;
	}
	return dayjs(dueDate).toDate();
}

export default function EditTaskForm({
	task,
	draftKey,
	updateTask,
	saveTask,
	tagsOptions,
	projectOptions,
	onCancel,
	saving
}: EditTaskFormProps) {
	const [saveError, setSaveError] = useState('');
	const [submitting, setSubmitting] = useState(false);
	const pending = useRef(false);
	const form = useForm<EditTaskFormData>({
		defaultValues: {
			project_id: task?.projectId ?? null,
			title: task ? task.title : '',
			status: task ? task.status : undefined,
			description: task ? task.description : '',
			priority: task ? task.priority : 'medium',
			due_date: getInitialDueDate(task?.dueDate),
			hours: task && task.hours ? task.hours : { fact: 0, planned: 0 },
			budget: task && task.budget ? task.budget : { fact: 0, planned: 0 },
			note: task ? task.note : undefined,
			tags: task?.tags?.map((tag) => tag.name) ?? [],
			task_images: task?.taskImages ?? []
		}
	});

	const { handleSubmit, control, getValues } = form;
	const taskId = task && 'id' in task ? task.id : undefined;
	const clearDraft = useTaskFormDraft(form, saveTask ? draftKey : undefined);

	const toTask = useCallback(
		(data: EditTaskFormData): TaskWithoutCreatedBy | NewTask => ({
			...(task ?? ({} as Task)),

			title: data.title,
			projectId: data.project_id ?? undefined,
			status: data.status,
			description: data.description,
			priority: data.priority,
			dueDate: data.due_date ?? new Date(0),
			hours: data.hours,
			budget: data.budget,
			note: data.note,
			tags: data.tags?.map((tag) => {
				return { name: tag };
			}),
			taskImages: data.task_images?.filter(
				(image): image is string => typeof image === 'string'
			)
		}),
		[task]
	);

	const values = useWatch({ control });
	const notifyTaskChange = useEffectEvent(() => {
		updateTask(toTask(getValues()));
	});
	useEffect(() => {
		notifyTaskChange();
	}, [values]);

	const onSubmit = async (data: EditTaskFormData) => {
		if (!saveTask || pending.current || saving) {
			return;
		}
		pending.current = true;
		setSubmitting(true);
		setSaveError('');
		try {
			let resolvedTaskId = taskId;
			let imageUrls = (data.task_images ?? []).filter(
				(image): image is string => typeof image === 'string'
			);
			const newImages = (data.task_images ?? []).filter(
				(image): image is File => image instanceof File
			);
			let taskToSave = toTask({ ...data, task_images: imageUrls });
			if (resolvedTaskId == null && newImages.length > 0) {
				const created = await createTaskReq(toCreateTaskRequest(taskToSave));
				resolvedTaskId =
					typeof created === 'object' && created !== null
						? created.id
						: undefined;
				if (resolvedTaskId == null) {
					throw new Error('Загрузка изображений недоступна в демо режиме');
				}
			}
			if (resolvedTaskId != null && newImages.length > 0) {
				const uploadedUrls = await Promise.all(
					newImages.map((image) => uploadTaskImage(resolvedTaskId!, image))
				);
				imageUrls = [...imageUrls, ...uploadedUrls];
				taskToSave = toTask({ ...data, task_images: imageUrls });
			}
			if (taskId != null || newImages.length === 0) {
				updateTask(taskToSave);
				await saveTask(taskToSave);
			}
			clearDraft(data);
		} catch (error) {
			const status =
				error instanceof RequestError ? Number(error.statusCode) : 0;
			const messages: Record<number, string> = {
				401: 'Сессия истекла — войдите в аккаунт снова',
				403: 'У вас нет прав на сохранение задачи',
				404: 'Задача не найдена — обновите страницу',
				409: 'Задача была изменена — обновите страницу перед сохранением',
				422: 'Проверьте данные задачи и сохраните снова'
			};
			setSaveError(
				messages[status] ?? 'Не удалось сохранить задачу — попробуйте позже'
			);
		} finally {
			pending.current = false;
			setSubmitting(false);
		}
	};

	return (
		<Card
			className={styles.card}
			variant={'borderless'}
			classNames={{ body: styles.cardBody }}
		>
			<div className={styles.header}>
				<Title level={4} className={styles.title}>
					Редактирование задачи
				</Title>
				<Text type="secondary" className={styles.subtitle}>
					Обновите информацию и сохраните изменения
				</Text>
			</div>

			<Divider className={styles.divider} />
			{draftKey && saveTask && (
				<Text type="secondary">
					Черновик автоматически сохраняется в этом браузере
				</Text>
			)}

			<Form
				layout="vertical"
				disabled={!saveTask}
				onFinish={() => handleSubmit(onSubmit)()}
			>
				<section className={styles.section}>
					{projectOptions && (
						<Controller
							name="project_id"
							control={control}
							render={({ field }) => (
								<Form.Item label="Проект">
									<Select
										value={field.value ?? undefined}
										onChange={(value) => field.onChange(value ?? null)}
										options={projectOptions}
										allowClear
										showSearch={{ optionFilterProp: 'label' }}

										size="large"
										placeholder="Без проекта"
									/>
								</Form.Item>
							)}
						/>
					)}

					<Controller
						name="title"
						control={control}
						rules={{ required: 'Введите название задачи' }}
						render={({ field, fieldState }) => (
							<Form.Item
								label="Название"
								validateStatus={fieldState.error ? 'error' : ''}
								help={getFormErrorMessage(fieldState.error)}
							>
								<Input
									{...field}
									size="large"
									placeholder="Например: Подготовить отчёт"
								/>
							</Form.Item>
						)}
					/>

					<Controller
						name="description"
						control={control}
						render={({ field, fieldState }) => (
							<Form.Item
								label="Описание"
								validateStatus={fieldState.error ? 'error' : ''}
								help={getFormErrorMessage(fieldState.error)}
							>
								<TextArea
									{...field}
									autoSize={{ minRows: 3, maxRows: 8 }}
									maxLength={500}
									placeholder="Опишите детали задачи..."
								/>
							</Form.Item>
						)}
					/>

					<div className={styles.row}>
						<Controller
							name="status"
							control={control}
							render={({ field, fieldState }) => (
								<Form.Item
									label="Статус"
									className={styles.col}
									validateStatus={fieldState.error ? 'error' : ''}
									help={getFormErrorMessage(fieldState.error)}
								>
									<Select
										{...field}
										size="large"
										options={STATUS_OPTIONS}
										placeholder="Выберите статус"
									/>
								</Form.Item>
							)}
						/>

						<Controller
							name="priority"
							control={control}
							render={({ field, fieldState }) => (
								<Form.Item
									label="Приоритет"
									className={styles.col}
									validateStatus={fieldState.error ? 'error' : ''}
									help={getFormErrorMessage(fieldState.error)}
								>
									<Select
										{...field}
										size="large"
										options={PRIORITY_OPTIONS}
										placeholder="Выберите приоритет"
									/>
								</Form.Item>
							)}
						/>

						<Controller
							name="due_date"
							control={control}
							render={({ field, fieldState }) => (
								<Form.Item
									label="Срок"
									className={styles.col}
									validateStatus={fieldState.error ? 'error' : ''}
									help={getFormErrorMessage(fieldState.error)}
								>
									<DatePicker
										value={field.value ? dayjs(field.value) : null}
										onChange={(d) => field.onChange(d ? d.toDate() : null)}
										size="large"
										format="DD.MM.YYYY"
										className={styles.fullWidth}
										placeholder="Выберите дату"
									/>
								</Form.Item>
							)}
						/>
					</div>
				</section>

				<Divider className={styles.divider} />

				<details className={styles.details}>
					<summary>Часы и бюджет</summary>
					<section className={styles.section}>
						<div className={styles.grid2}>
							<div className={styles.group}>
								<Text type="secondary" className={styles.groupLabel}>
									Часы
								</Text>
								<div className={styles.row}>
									<Controller
										name="hours.planned"
										control={control}
										render={({ field }) => (
											<Form.Item label="План" className={styles.col}>
												<InputNumber
													{...field}
													min={0}
													step={0.5}
													size="large"
													className={styles.fullWidth}
													placeholder="0"
												/>
											</Form.Item>
										)}
									/>
									<Controller
										name="hours.fact"
										control={control}
										render={({ field }) => (
											<Form.Item label="Факт" className={styles.col}>
												<InputNumber
													{...field}
													min={0}
													step={0.5}
													size="large"
													className={styles.fullWidth}
													placeholder="0"
												/>
											</Form.Item>
										)}
									/>
								</div>
							</div>

							<div className={styles.group}>
								<Text type="secondary" className={styles.groupLabel}>
									Бюджет
								</Text>
								<div className={styles.row}>
									<Controller
										name="budget.planned"
										control={control}
										render={({ field }) => (
											<Form.Item label="План" className={styles.col}>
												<InputNumber
													{...field}
													min={0}
													size="large"
													className={styles.fullWidth}
													placeholder="0"
												/>
											</Form.Item>
										)}
									/>
									<Controller
										name="budget.fact"
										control={control}
										render={({ field }) => (
											<Form.Item label="Факт" className={styles.col}>
												<InputNumber
													{...field}
													min={0}
													size="large"
													className={styles.fullWidth}
													placeholder="0"
												/>
											</Form.Item>
										)}
									/>
								</div>
							</div>
						</div>
					</section>
				</details>

				<Divider className={styles.divider} />

				<details className={styles.details}>
					<summary>Теги, изображения и заметка</summary>
					<section className={styles.section}>
						<Controller
							name="tags"
							control={control}
							render={({ field }) => (
								<Form.Item label="Теги">
									<Select
										{...field}
										mode="tags"
										options={tagsOptions}
										size="large"
										placeholder="Добавьте теги и нажмите Enter"
										tokenSeparators={[',']}
									/>
								</Form.Item>
							)}
						/>

						<Controller
							name="task_images"
							control={control}
							render={({ field }) => (
								<Form.Item label="Изображения">
									<Upload
										listType="picture-card"
										beforeUpload={() => false}
										fileList={(field.value ?? []).map((image, i) => ({
											uid: String(i),
											name: typeof image === 'string' ? `image-${i}` : image.name,
											status: 'done' as const,
											...(typeof image === 'string'
												? { url: image }
												: { originFileObj: image as never })
										}))}
										onChange={({ fileList }) => {
											const images: (string | File)[] = [];
											for (const file of fileList) {
												if (file.url) {
													images.push(file.url);
												} else if (file.originFileObj) {
													images.push(file.originFileObj);
												}
											}
											field.onChange(images);
										}}
										accept="image/jpeg,image/png,image/gif,image/webp"
										multiple
									>
										<Button icon={<UploadOutlined />} type="text">
											Загрузить
										</Button>
									</Upload>
								</Form.Item>
							)}
						/>

						<Controller
							name="note"
							control={control}
							render={({ field }) => (
								<Form.Item label="Заметка">
									<div className={styles.noteRow}>
										<Segmented
											value={field.value?.kind ?? 'info'}
											onChange={(kind) =>
												field.onChange({
													kind,
													label: field.value?.label ?? '',
													text: field.value?.text ?? ''
												})
											}
											options={[
												{ label: 'Инфо', value: 'info' },
												{ label: 'Важно', value: 'danger' }
											]}
										/>
										<Input
											value={field.value?.label}
											onChange={(e) =>
												field.onChange({
													kind: field.value?.kind ?? 'info',
													label: e.target.value,
													text: field.value?.text ?? ''
												})
											}
											size="large"
											placeholder="Заголовок заметки"
										/>
									</div>
									<TextArea
										value={field.value?.text}
										onChange={(e) =>
											field.onChange({
												kind: field.value?.kind ?? 'info',
												label: field.value?.label ?? '',
												text: e.target.value
											})
										}
										rows={2}
										className={styles.noteText}
										placeholder="Текст заметки..."
									/>
								</Form.Item>
							)}
						/>
					</section>
				</details>

				<Divider className={styles.divider} />

				{saveError && (
					<Alert
						type="error"
						showIcon
						title={saveError}
						action={
							<Button
								htmlType="submit"
								disabled={!saveTask || submitting || saving}
							>
								Повторить
							</Button>
						}
					/>
				)}
				<Space className={styles.actions}>
					<Button
						size="large"
						type="primary"
						htmlType="submit"
						disabled={!saveTask}
						loading={saving || submitting}
					>
						Сохранить
					</Button>
					<Button size="large" onClick={onCancel}>
						Отмена
					</Button>
				</Space>
			</Form>
		</Card>
	);
}
