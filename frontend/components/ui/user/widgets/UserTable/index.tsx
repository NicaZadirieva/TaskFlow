'use client';

import '@/components/ui/shared/user-table.css';
import changeUserReq from '@/api/requests/user/change_user/client/req';
import { TenantRole, User } from '@/entities/user.interface';
import { Button, message } from 'antd';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import UserEditor from '../../entities/UserEditor';
import DesktopUserTable from '../../entities/DesktopUserTable';
import MobileUserTable from '../../entities/MobileUserTable';
import useQualificationEnabled from '@/hooks/useQualificationEnabled';

export default function UserTable({
	users,
	canEdit
}: {
	users: User[];
	canEdit: boolean;
}) {
	const qualificationEnabled = useQualificationEnabled(canEdit);
	const [editingRecord, setEditingRecord] = useState<User | null>(null);
	const router = useRouter();
	const onEdit = (record: User) => {
		setEditingRecord(record);
	};

	const onSave = async (user: User) => {
		// Если роль — клиент, сбрасываем стоимость часа
		const normalized: User =
			user.role === TenantRole.CLIENT
				? { ...user, hourlyRate: undefined }
				: user;
		try {
			await changeUserReq(normalized.id, normalized);
			// TODO: заменить на React.Query или похожие средства next.js
			router.refresh();
			message.success('Обновление данных прошло успешно');
			return true;
		} catch (e) {
			console.error('Ошибка обновления данных', e);
			message.error('Ошибка обновления данных');
			return false;
		}
	};

	const onReset = () => setEditingRecord(null);

	return (
		<>
			{canEdit && (
				<Link href="/users/new">
					<Button type="primary">Создать пользователя</Button>
				</Link>
			)}

			<DesktopUserTable
				qualificationEnabled={qualificationEnabled}
				onEdit={canEdit ? onEdit : undefined}
				dataSource={users}
			/>

			<MobileUserTable
				qualificationEnabled={qualificationEnabled}
				onEdit={canEdit ? onEdit : undefined}
				dataSource={users}
			/>

			{/* Модальное окно редактирования 
	  TODO: доступно только OWNER*/}
			<UserEditor
				qualificationEnabled={qualificationEnabled}
				onSave={onSave}
				editingRecord={editingRecord}
				onReset={onReset}
			/>
		</>
	);
}
