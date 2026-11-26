import InvitationLoading from '@/components/ui/invitation/features/InvitationLoading';
import InvitationTheme from '@/components/ui/invitation/features/InvitationTheme';
import InvitationHeader from '@/components/ui/invitation/features/InvitationHeader';
import styles from './page.module.css';

/** Render the public invitation loading boundary. */
export default function Loading() {
	return (
		<InvitationTheme>
			<div className={styles.page} lang="ru">
				<InvitationHeader />
				<InvitationLoading />
			</div>
		</InvitationTheme>
	);
}
