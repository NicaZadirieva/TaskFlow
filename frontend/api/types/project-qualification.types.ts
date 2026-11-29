export interface ProjectQualificationCoefficient {
	role: string;
	level: number;
	coefficient: number;
}

export interface ProjectQualificationSettings {
	mode: 'standard' | 'coefficients';
	coefficients: ProjectQualificationCoefficient[];
}
