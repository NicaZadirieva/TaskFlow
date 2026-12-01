import {
	Button,
	Alert,
	Empty,
	Form,
	AutoComplete,
	InputNumber,
	Select,
	Typography
} from 'antd';
import styles from './EditProjectRatesForm.module.css';
import type { ProjectRate } from '@/api/types/project-rate.types';
import type { FormInstance } from 'antd';
import type { User } from '@/entities/user.interface';
/** Edit specialist roles and rates with duplicate validation and an explicit save. */
export default function EditProjectRatesForm({
	form,
	saving,
	dirty,
	onDirtyChange,
	currentRates,
	rates,
	users,
	onSubmit,
	getRateHint
}: {
	form: FormInstance<{ rates: ProjectRate[] }>;
	saving: boolean;
	dirty: boolean;
	onDirtyChange: (dirty: boolean) => void;
	currentRates: ProjectRate[];
	rates: ProjectRate[];
	users: User[];
	onSubmit: (values: { rates: ProjectRate[] }) => Promise<void>;
	getRateHint: (userId?: number, role?: string) => string;
}) {
	return (
		<Form
			form={form}
			layout="vertical"
			initialValues={{ rates: rates ?? [] }}
			onFinish={onSubmit}
			disabled={saving}
			onValuesChange={() => onDirtyChange(true)}
		>
			<Form.List name="rates">
				{(fields, { add, remove }) => (
					<>
						{fields.length === 0 && (
							<Empty
								description="В проекте пока нет согласованных ставок. Добавьте специалиста и сохраните его роль со ставкой."
								image={Empty.PRESENTED_IMAGE_SIMPLE}
							/>
						)}
						{fields.map(({ key, name, ...rest }) => (
							<div key={key} className={styles.rateCard}>
								<div className={styles.row}>
									<Form.Item
										{...rest}
										name={[name, 'user_id']}
										label="Специалист"
										rules={[
											{ required: true, message: 'Выберите специалиста' }
										]}
									>
										<Select
											className={styles.userSelect}
											placeholder="Выберите специалиста"
											onChange={() => {
												form.setFieldValue(['rates', name, 'role'], undefined);
												form.setFieldValue(['rates', name, 'hourly_rate'], undefined);
											}}
											showSearch={{ optionFilterProp: 'label' }}
											options={(users ?? [])
												.filter((u) => u.isActive && u.role !== 'CLIENT')
												.map((u) => ({ value: u.id, label: u.name }))}
										/>
									</Form.Item>
									<Form.Item
										{...rest}
										name={[name, 'role']}
										label="Роль"
										rules={[
											{
												required: true,
												whitespace: true,
												message: 'Укажите роль в задаче'
											},
											{ max: 15, message: 'Не более 15 символов' },
											{
												validator: async (_, value) => {
													const rows: ProjectRate[] =
														form.getFieldValue('rates') ?? [];
													if (
														rows.some(
															(row, index) =>
																index !== name &&
																row?.user_id === rows[name]?.user_id &&
																row?.role?.trim() === value?.trim()
														)
													) {
														throw new Error(
															'У специалиста уже есть ставка для этой роли'
														);
													}
												}
											}
										]}
									>
										<AutoComplete
											placeholder="Выберите роль из квалификации"
											maxLength={15}
											options={(users.find((user) => user.id === currentRates[name]?.user_id)?.qualifications ?? []).map(({ role }) => ({ value: role }))}
										/>
									</Form.Item>
									<Form.Item
										{...rest}
										name={[name, 'hourly_rate']}
										label="Ставка, ₽/ч"
										rules={[
											{
												required: true,
												type: 'number',
												min: 0,
												message: 'Укажите ставку от 0 ₽/ч'
											}
										]}
									>
										<InputNumber
											className={styles.userSelect}
											min={0}
											precision={0}
											placeholder="Например, 1500"
										/>
									</Form.Item>
									<Button
										danger
										onClick={() => {
											remove(name);
											onDirtyChange(true);
										}}
										aria-label={`Удалить строку ставки ${name + 1}`}
									>
										Удалить
									</Button>
								</div>
								<Alert
									type="info"
									showIcon
									title={getRateHint(
										currentRates[name]?.user_id,
										currentRates[name]?.role
									)}
								/>
								{users?.find((user) => user.id === currentRates[name]?.user_id)
									?.hourlyRate != null && (
									<Button
										type="link"
										onClick={() => {
											const user = users?.find(
												(user) => user.id === currentRates[name]?.user_id
											);
											form.setFieldValue(
												['rates', name, 'hourly_rate'],
												user?.hourlyRate
											);
											onDirtyChange(true);
										}}
									>
										Подставить ставку по умолчанию
									</Button>
								)}
							</div>
						))}
						<Button
							type="dashed"
							block
							onClick={() => {
								add();
								onDirtyChange(true);
							}}
						>
							Добавить специалиста и роль
						</Button>
					</>
				)}
			</Form.List>
			<div className={styles.actions}>
				<Button
					type="primary"
					htmlType="submit"
					loading={saving}
					disabled={!dirty}
				>
					Сохранить роли и ставки
				</Button>
				<Button
					disabled={!dirty || saving}
					onClick={() => {
						form.setFieldsValue({ rates: rates ?? [] });
						onDirtyChange(false);
					}}
				>
					Отменить изменения
				</Button>
				{dirty && (
					<Typography.Text type="warning" role="status">
						Есть несохранённые изменения
					</Typography.Text>
				)}
			</div>
		</Form>
	);
}
