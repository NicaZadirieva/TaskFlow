'use client';

import { Alert } from 'antd';

/** Explains task restrictions to a client, including hidden backlog in lists. */
export default function ClientTaskNotice({
	backlog = true
}: {
	backlog?: boolean;
}) {
	return (
		<Alert
			type="info"
			showIcon
			title="Вы не можете создавать задачи"
			style={{ marginBottom: 15 }}
			description={
				backlog
					? 'Бэклог скрыт. Задачи со статусом BACKLOG не отображаются в списках.'
					: undefined
			}
		/>
	);
}
