import TaskAnalytics from '@/components/ui/task/widgets/TaskAnalytics/TaskAnalytics';
import styles from './page.module.css';

export default function Home() {
	return (
		<main>
			<header className={styles.header}>
				<h1 className={styles.title}>Аналитика</h1>
				<p className={styles.description}>
					Приоритеты, сроки и затраты — обзор доступных вам задач.
				</p>
			</header>
			<TaskAnalytics />
		</main>
	);
}
