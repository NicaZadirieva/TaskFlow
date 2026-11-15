import styles from './index.module.css';

export default function FilterSelectionLabel({
	count,
	filterName
}: {
	count: number;
	filterName: string;
}) {
	return (
		<span className={styles.label}>
			{filterName}
			<span className={styles.badge}>{count}</span>
		</span>
	);
}
