'use client';

import { Form, Input, InputNumber, Select, Typography } from 'antd';

/** Edits local work hours and their IANA timezone. */
export default function WorkScheduleFields() {
	return (
		<>
			<Typography.Paragraph type="secondary">
				Время интерпретируется в указанной timezone. По умолчанию 09:00–18:00.
			</Typography.Paragraph>
			<Form.Item
				name={['work_schedule', 'timezone']}
				label="Часовой пояс (IANA)"
				rules={[{ required: true }]}
			>
				<Input placeholder="Europe/Moscow" />
			</Form.Item>
			<Form.Item
				name={['work_schedule', 'strategy']}
				label="Стратегия переработок"
				rules={[{ required: true }]}
			>
				<Select
					options={[
						{ value: 'interval', label: 'Рабочий интервал' },
						{ value: 'daily_norm', label: 'Норма часов в день' }
					]}
				/>
			</Form.Item>
			<Form.Item noStyle shouldUpdate>
				{({ getFieldValue }) =>
					getFieldValue(['work_schedule', 'strategy']) === 'daily_norm' ? (
						<Form.Item
							name={['work_schedule', 'daily_hours']}
							label="Норма часов в день"
							rules={[{ required: true }]}
						>
							<InputNumber min={0.01} max={24} precision={2} />
						</Form.Item>
					) : (
						<>
							<Form.Item
								name={['work_schedule', 'start']}
								label="Начало рабочего интервала"
								rules={[{ required: true }]}
							>
								<Input type="time" />
							</Form.Item>
							<Form.Item
								name={['work_schedule', 'end']}
								label="Конец рабочего интервала"
								rules={[{ required: true }]}
							>
								<Input type="time" />
							</Form.Item>
						</>
					)
				}
			</Form.Item>
		</>
	);
}
