import type { Metadata } from 'next';
import AcceptInvitationForm from '@/components/ui/assignees/features/AcceptInvitationForm';
import InvitationHeader from '@/components/ui/invitation/features/InvitationHeader';
import InvitationIntro from '@/components/ui/invitation/features/InvitationIntro';
import InvitationSteps from '@/components/ui/invitation/features/InvitationSteps';
import InvitationFooter from '@/components/ui/invitation/features/InvitationFooter';
import InvitationTheme from '@/components/ui/invitation/features/InvitationTheme';
import styles from './page.module.css';

export const metadata: Metadata = {
	title: 'Приглашение в TaskFlow',
	description:
		'Примите приглашение на задачу и присоединитесь к команде в TaskFlow.',
	openGraph: {
		title: 'Приглашение в TaskFlow',
		description: 'Ваша следующая задача начинается здесь.'
	},
	referrer: 'no-referrer',
	robots: { index: false, follow: false }
};

/** Display public registration for the recipient of a task invitation. */
export default async function InvitationPage({
	searchParams
}: {
	searchParams: Promise<{ token?: string | string[] }>;
}) {
	const params = await searchParams;
	const token = typeof params.token === 'string' ? params.token : '';
	return (
		<InvitationTheme>
			<div className={styles.page} lang="ru">
				<InvitationHeader />
				<main className={styles.container}>
					<AcceptInvitationForm token={token}>
						<InvitationIntro />
						<InvitationSteps />
					</AcceptInvitationForm>
				</main>
				<InvitationFooter />
			</div>
		</InvitationTheme>
	);
}
