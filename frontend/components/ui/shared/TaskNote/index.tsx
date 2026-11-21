'use client';

import cn from 'classnames';
import { WarningOutlined, InfoCircleOutlined } from '@ant-design/icons';
import styles from './index.module.css';
import { Tooltip } from 'antd';

export { DefaultTaskNote } from './DefaultTaskNote';

export default function TaskNote({
	note
}: {
	note: { kind: 'danger' | 'info'; label: string; text: string };
}) {
	const isDanger = note.kind === 'danger';

	return (
		<Tooltip title={note.text}>
			<div
				className={cn(
					styles.note,
					isDanger ? styles.noteDanger : styles.noteInfo
				)}
			>
				{isDanger ? (
					<WarningOutlined className={cn(styles.icon, styles.iconDanger)} />
				) : (
					<InfoCircleOutlined className={cn(styles.icon, styles.iconInfo)} />
				)}

				<span className={styles.label}>{note.label}:</span>
				<span className={styles.text}>{note.text}</span>
			</div>
		</Tooltip>
	);
}
