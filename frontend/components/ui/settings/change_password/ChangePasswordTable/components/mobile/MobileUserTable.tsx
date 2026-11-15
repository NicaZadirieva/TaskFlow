import cn from 'classnames';
import styles from './index.module.css';
import { User } from '@/entities/user.interface';
import { Card, Tag, Typography } from 'antd';
const { Text } = Typography;
export default function MobileUserTable({
	dataSource,
	selectedUser,
	selectUser
}: {
	dataSource: User[];
	selectedUser: User | null;
	selectUser: (user: User) => void;
}) {
	return (
		<div className="user-table-mobile">
			{dataSource.map((user) => {
				const isSelected = selectedUser && user.id === selectedUser.id;
				return (
					<Card
						key={user.id}
						size="small"
						className={cn(styles.userCard, { [styles.selected]: isSelected })}

						classNames={{ body: styles.cardBody }}
						onClick={() => selectUser(user)}
					>
						<div className={styles.userDetails}>
							<div className={styles.userHeading}>
								<Text strong className={styles.userName}>
									{user.name}
								</Text>
								<Tag color="blue">{user.role}</Tag>
							</div>
							<Text type="secondary" className={styles.email}>
								{user.email}
							</Text>
						</div>
					</Card>
				);
			})}
		</div>
	);
}
