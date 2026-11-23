import { Button, Input } from 'antd';
import styles from './index.module.css';
/** Submit a nonempty comment and retain its draft when submission fails. */
export default function AddTaskComment({
	text,
	onTextChange,
	saving,
	loading,
	onSubmit
}: {
	text: string;
	onTextChange: (text: string) => void;
	saving: boolean;
	loading: boolean;
	onSubmit: () => Promise<void>;
}) {
	return (
		<div className={styles.form}>
			<Input.TextArea
				aria-label="Комментарий"
				placeholder="Напишите комментарий"
				value={text}
				onChange={(event) => onTextChange(event.target.value)}
				maxLength={10000}
				autoSize={{ minRows: 2, maxRows: 6 }}
				disabled={saving}
			/>
			<Button
				type="primary"
				onClick={onSubmit}
				loading={saving}
				disabled={!text.trim() || loading}
			>
				Отправить комментарий
			</Button>
		</div>
	);
}
