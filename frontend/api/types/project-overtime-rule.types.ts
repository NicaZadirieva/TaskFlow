export type ProjectOvertimeApplicationOrder = 'daily' | 'cumulative';

export interface ProjectOvertimeSpecialistRule {
	user_id: number;
	threshold_hours: number;
	first_hours_coefficient: number;
	subsequent_hours_coefficient: number;
	application_order: ProjectOvertimeApplicationOrder;
}

export interface ProjectOvertimeRule {
	specialists: ProjectOvertimeSpecialistRule[];
}
