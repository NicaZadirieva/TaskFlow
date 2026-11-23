import styles from './index.module.css';
import { TenantRole, User } from '@/entities/user.interface';
import { buildUserStatus } from '@/utils/buildUserStatus/buildUserStatus';
import { Button, Card, Tag, Typography } from 'antd';

const { Text } = Typography;

export default function MobileUserTable({
	dataSource,
	onEdit
}: {
	dataSource: User[];
	onEdit?: (item: User) => void;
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
									: `${item.hourly_rate ?? '—'} ₽/ч`}
							</Text>
						</div>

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
