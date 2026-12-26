'use client';

import { useEffect } from 'react';
import { CheckCircleFilled } from '@ant-design/icons';
import styles from './index.module.css';

const AUTO_HIDE_MS = 5000;

/**
 * Bottom toast shown after a card move with an undo action.
 * Hides itself after a few seconds; `messageId` restarts the timer on a new move.
 */
export default function TaskDragToast({
	message,
	messageId,
	onUndo,
	onDismiss
}: {
	message: string;
	messageId: number;
	onUndo: () => void;
	onDismiss: () => void;
}) {
	useEffect(() => {
		const timer = window.setTimeout(onDismiss, AUTO_HIDE_MS);
		return () => window.clearTimeout(timer);
	}, [messageId, onDismiss]);

	return (
		<div role="status" data-name="Toast" className={styles.toast}>
			<CheckCircleFilled className={styles.icon} />
			<span className={styles.text}>{message}</span>
			<span className={styles.spacer} />
			<button type="button" className={styles.undo} onClick={onUndo}>
				Отменить
			</button>
		</div>
	);
}
