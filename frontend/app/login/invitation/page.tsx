import type { Metadata } from 'next';
import AcceptInvitationForm from '@/components/ui/assignees/features/AcceptInvitationForm';
import styles from './page.module.css';

export const metadata: Metadata = {
	title: 'Приглашение в TaskFlow',
	referrer: 'no-referrer',
	robots: { index: false, follow: false }
};

/** Display public registration for the recipient of a task invitation. */
export default async function InvitationPage({
	searchParams
}: {
	searchParams: Promise<{ token?: string }>;
}) {
	const { token = '' } = await searchParams;
	return (
		<main className={styles.container}>
			<h1>Приглашение в TaskFlow</h1>
			<AcceptInvitationForm token={token} />
		</main>
	);
}
