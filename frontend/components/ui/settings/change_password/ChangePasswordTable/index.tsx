'use client';

import '@/components/ui/shared/user-table.css';
import styles from './index.module.css';
import { Button } from 'antd';
import { useState } from 'react';

import { User } from '@/entities/user.interface';
import ChangePasswordModel from '../ChangePasswordModal';
import DesktopUserTable from './components/desktop/DesktopUserTable';
import MobileUserTable from './components/mobile/MobileUserTable';

export default function ChangePasswordTable({ users }: { users: User[] }) {
	const [dataSource] = useState<User[]>(users);
	const [selectedKey, setSelectedKey] = useState<React.Key | null>(null);
	const [isModalOpen, setModalOpen] = useState<boolean>(false);
	const selectedUser = dataSource.find((u) => u.id === selectedKey) ?? null;

	const openPasswordModal = () => {
		if (!selectedUser) {
			return;
		}
		setModalOpen(true);
	};

	return (
		<>
			<div className={styles.actions}>
				<Button
					type="primary"
					disabled={!selectedUser}
					onClick={openPasswordModal}
				>
					Изменить пароль
					{selectedUser ? ` (${selectedUser.name})` : ''}
				</Button>
			</div>

			<DesktopUserTable
				dataSource={dataSource}
				onChooseRow={(row: User) => setSelectedKey(row.id)}
			/>

			<MobileUserTable
				dataSource={dataSource}
				selectUser={(row: User) => setSelectedKey(row.id)}
				selectedUser={selectedUser}
			/>

			<ChangePasswordModel
				selectedUser={selectedUser}
				hideModal={() => setModalOpen(false)}
				isOpen={isModalOpen}
			/>
		</>
	);
}
