'use client';

import { Button, Form, Input, Select, Space } from 'antd';

/** Edits qualification levels paired with unique, explicitly named working roles. */
export default function RoleQualifications() {
	return (
		<Form.List name="qualifications" rules={[{
			validator: async (_, values: { role?: string }[] = []) => {
				const roles = values.map((value) => value?.role?.trim()).filter(Boolean);
				if (new Set(roles).size !== roles.length) {
					throw new Error('Рабочие роли не должны повторяться');
				}
			}
		}]}>
			{(fields, { add, remove }, { errors }) => (
				<>
					{fields.map(({ key, name, ...rest }) => (
						<Space key={key} align="start" wrap>
							<Form.Item {...rest} name={[name, 'role']} label="Рабочая роль"
								rules={[{ required: true, whitespace: true, max: 15, message: 'Введите рабочую роль (до 15 символов)' }]}>
								<Input placeholder="Например, Backend" maxLength={15} />
							</Form.Item>
							<Form.Item {...rest} name={[name, 'level']} label="Уровень квалификации"
								rules={[{ required: true, message: 'Выберите уровень для роли' }]}>
								<Select placeholder="Выберите уровень" options={[1, 2, 3, 4, 5].map((value) => ({ value, label: `Уровень ${value}` }))} />
							</Form.Item>
							<Button onClick={() => remove(name)}>Удалить роль</Button>
						</Space>
					))}
					<Form.Item>
						<Button onClick={() => add()}>Добавить квалификацию по роли</Button>
						<Form.ErrorList errors={errors} />
					</Form.Item>
				</>
			)}
		</Form.List>
	);
}
