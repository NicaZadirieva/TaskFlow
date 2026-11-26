'use client';

import { Modal } from 'antd';

/** Show explicit placeholders until the service supplies its legal documents. */
export default function InvitationLegal({
	document,
	onClose
}: {
	document: 'terms' | 'privacy' | null;
	onClose: () => void;
}) {
	return (
		<Modal
			open={document !== null}
			title={
				document === 'terms'
					? 'Условия использования'
					: 'Политика конфиденциальности'
			}
			onCancel={onClose}
			onOk={onClose}
			okText="Понятно"
			cancelButtonProps={{ hidden: true }}
		>
			<p>
				Это место для юридического текста. До публикации владелец сервиса должен
				добавить действующий документ и сведения об операторе данных.
			</p>
		</Modal>
	);
}
