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
					<details>
						<summary>Как выбрать уровень: junior, middle, senior</summary>
						<p>Оценивайте отдельно каждую рабочую роль по выполненным задачам, самостоятельности и сложности решений. Клиенту квалификация не назначается.</p>
						<ul>
							<li>1 — Junior: выполняет простые задачи по инструкции, нуждается в регулярной помощи и проверке.</li>
							<li>2 — Junior+: самостоятельно решает типовые простые задачи, в новых ситуациях нужна помощь.</li>
							<li>3 — Middle: самостоятельно доводит задачи средней сложности до результата, оценивает сроки и учитывает риски.</li>
							<li>4 — Senior: решает сложные и неопределённые задачи, выбирает подход, отвечает за качество решений и помогает коллегам.</li>
							<li>5 — Senior / эксперт: решает наиболее сложные задачи роли, определяет подходы для команды и развивает её практики.</li>
						</ul>
						<p>Выбирайте уровень, который подтверждается устойчивыми результатами. Стаж и ставка сами по себе не определяют уровень. Если данных мало, оставьте квалификацию неуказанной.</p>
					</details>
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
