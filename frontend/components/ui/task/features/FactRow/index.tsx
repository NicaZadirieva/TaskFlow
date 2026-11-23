import cn from 'classnames';
import styles from './index.module.css';

export const FactRow: React.FC<{
	label: string;
	value: string;
	isOverdue?: boolean;
}> = ({ label, value, isOverdue }) => (
	<div className={styles.row}>
		<span className={styles.label}>{label}</span>
		<span
			className={cn(styles.value, {
				[styles.overdue]: isOverdue === true,
				[styles.onTime]: isOverdue === false
			})}
		>
			{value}
		</span>
	</div>
);
