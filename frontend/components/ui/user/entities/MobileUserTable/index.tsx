import styles from './index.module.css';
import { TenantRole, User } from '@/entities/user.interface';
import { buildUserStatus } from '@/utils/buildUserStatus/buildUserStatus';
import { Button, Card, Tag, Typography } from 'antd';

const { Text } = Typography;

export default function MobileUserTable({
	dataSource,
	onEdit,
	qualificationEnabled = false
}: {
	dataSource: User[];
	onEdit?: (item: User) => void;
	qualificationEnabled?: boolean;
}) {
	return (
		<div className="user-table-mobile">
			{dataSource.map((item) => (
				<Card
					key={item.id}
					size="small"
					className={styles.userCard}
					classNames={{ body: styles.cardBody }}
				>
					<div className={styles.userDetails}>
						<div className={styles.userHeading}>
							<Text strong className={styles.userName}>
								{item.name}
							</Text>
							{buildUserStatus(item)}
						</div>

						<Text type="secondary" className={styles.email}>
							{item.email}
						</Text>

						<div className={styles.statusRow}>
							<Tag color="blue">{item.role}</Tag>
							<Text type="secondary" className={styles.hourlyRate}>
								{item.role === TenantRole.CLIENT
									? 'Клиент не имеет'
									: `${item.hourlyRate ?? '—'} ₽/ч`}
							</Text>
						</div>

						{qualificationEnabled && item.role !== TenantRole.CLIENT && (
							<Text type="secondary">Квалификация: {item.qualifications?.map(({ role, level }) => `${role}: ${level}`).join(', ') || 'Не указана'}</Text>
						)}
						{onEdit && (
							<Button
								type="link"
								className={styles.editButton}
								onClick={() => onEdit(item)}
							>
								Редактировать
							</Button>
						)}
					</div>
				</Card>
			))}
		</div>
	);
}
