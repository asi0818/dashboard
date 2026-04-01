import { useQuery } from '@tanstack/react-query';
import { httpClient } from '~/libs/httpClient';

export interface ISimulator {
    id: number;
    comCode: string | null;
    buseoCode: string | null;
    simCategory: string | null;
    simFormat: string | null;
    simClass: string | null;
    simGrade: string | null;
    userId: string | null;
    simStatus: string | null;
    simName: string | null;
    orgName: string | null;
    deptName: string | null;
    managerName: string | null;
}

export function useSimulators(org?: string) {
    return useQuery<ISimulator[]>({
        queryKey: ['simulators', org],
        queryFn: async () => {
            const url = org ? `/simulators?org=${encodeURIComponent(org)}` : '/simulators';
            const data: ISimulator[] = await httpClient(url);
            return data;
        },
    });
}
