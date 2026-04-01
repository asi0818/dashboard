import { useState, useMemo, useEffect } from 'react';
import { Link } from '@tanstack/react-router';
import { useSimulators, ISimulator } from '~/hooks/useSimulators';
import { useUserOrg, useDepartments } from '~/hooks/useUserOrg';

export default function Home() {
    const simulators = useSimulators();
    const userOrg = useUserOrg();
    const departments = useDepartments();
    const now = new Date();
    
    const [filterDept, setFilterDept] = useState('');

    // Handle 403 Error (No Registered Sim or Self Booking)
    const isNoSimError = simulators.error && (
        (simulators.error as any).cause === 403 || 
        (simulators.error.message && simulators.error.message.includes('NO_REGISTERED_SIM'))
    );

    const filteredSimulators = useMemo(() => {
        if (!simulators.data) return [];
        return simulators.data.filter(sim => {
            // "전체 부서" (filterDept='') shows all, otherwise filter by deptName
            if (filterDept && sim.deptName !== filterDept) return false;
            return true;
        });
    }, [simulators.data, filterDept]);

    if (isNoSimError) {
        return (
            <div className="w-screen min-h-screen bg-white flex items-center justify-center">
                <div className='w-full max-w-lg mx-auto flex flex-col justify-center min-h-[300px] px-8 space-y-6 border border-red-200 rounded-2xl py-12 shadow-2xl bg-white'>
                    <div className="text-center text-red-600 text-6xl">
                        <i className="fas fa-exclamation-triangle"></i>
                    </div>
                    <h2 className='text-2xl font-bold text-center text-gray-800'>등록된 훈련장비가 없습니다</h2>
                    <p className="text-center text-gray-600">
                        귀하의 소속 기관에 등록된 시뮬레이터가 없어 예약 시스템을 이용할 수 없습니다.<br/>
                        관리자에게 문의하여 장비를 등록해주세요.
                    </p>
                    <div className="text-center pt-4">
                        <button onClick={() => window.history.back()} className="px-6 py-2 bg-gray-600 text-white rounded hover:bg-gray-700">
                            돌아가기
                        </button>
                    </div>
                </div>
            </div>
        );
    }

    return (
        <div className="w-screen min-h-screen bg-white flex items-center justify-center p-4">
            <div className='w-full max-w-lg mx-auto flex flex-col min-h-[500px] px-6 py-8 space-y-6 border border-gray-200 rounded-2xl shadow-2xl bg-white'>
                <h1 className='text-3xl font-bold text-center text-gray-800 tracking-tight'>시뮬레이터 예약</h1>

                {simulators.isLoading && <div className="text-center py-10 text-gray-500">데이터를 불러오는 중입니다...</div>}
                
                {simulators.error && !isNoSimError && (
                    <div className='space-y-4 text-center'>
                        <p className='text-red-500 font-medium'>{simulators.error.message}</p>
                        {(simulators.error as any).cause === 401 && (
                             <Link to="/login" className='inline-block px-6 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 transition-colors'>로그인</Link>
                        )}
                    </div>
                )}

                {!simulators.isLoading && !simulators.error && (
                    <>
                        <div className="grid grid-cols-2 gap-3 bg-gray-50 p-4 rounded-xl">
                            <div>
                                <label className="block text-xs font-semibold text-gray-500 mb-1 uppercase tracking-wider">소속 기관</label>
                                <div className="w-full text-sm border border-gray-300 rounded-md shadow-sm px-3 py-2 bg-gray-100 text-gray-700">
                                {(() => {
                                    console.log('DEBUG userOrg:', userOrg.data, 'loading:', userOrg.isLoading, 'error:', userOrg.error);
                                    return userOrg.isLoading ? '로딩중...' : (userOrg.data?.orgName || '기관 정보 없음');
                                })()}
                                </div>
                            </div>
                            <div>
                                <label className="block text-xs font-semibold text-gray-500 mb-1 uppercase tracking-wider">부서 선택</label>
                                <select 
                                    className="w-full text-sm border-gray-300 rounded-md shadow-sm focus:border-blue-500 focus:ring-blue-500"
                                    value={filterDept}
                                    onChange={(e) => setFilterDept(e.target.value)}
                                >
                                    <option value="">전체 부서</option>
                                    {departments.data?.map(d => <option key={d.code} value={d.name}>{d.name}</option>)}
                                </select>
                            </div>
                        </div>

                        <div className="flex-1 overflow-y-auto max-h-[400px] px-1">
                            {filteredSimulators.length === 0 ? (
                                <p className="text-center text-gray-400 py-8">조건에 맞는 시뮬레이터가 없습니다.</p>
                            ) : (
                                <ul className="space-y-3">
                                    {filteredSimulators.map((sim) => (
                                        <li key={sim.id}>
                                            <Link
                                                to='/calendar/$slug'
                                                params={{ slug: String(sim.id) }}
                                                search={{ year: now.getFullYear(), month: now.getMonth() + 1 }}
                                                className="block p-4 bg-gradient-to-r from-blue-50 to-indigo-50 border border-blue-100 rounded-xl hover:shadow-lg hover:border-blue-300 transition-all duration-200 group"
                                            >
                                                <div className="flex justify-between items-start">
                                                    <div>
                                                        <h3 className="text-lg font-bold text-gray-800 group-hover:text-blue-700 transition-colors">
                                                            {sim.simName || sim.simCategory || '시뮬레이터'}
                                                        </h3>
                                                        <p className="text-sm text-gray-500 mt-1">
                                                            {sim.simFormat && <span className="mr-2">{sim.simFormat}</span>}
                                                            {sim.simClass && <span className="text-xs bg-blue-100 text-blue-700 px-2 py-0.5 rounded-full">{sim.simClass}</span>}
                                                        </p>
                                                        {(sim.orgName || sim.deptName) && (
                                                            <p className="text-xs text-gray-400 mt-2">
                                                                {sim.orgName}{sim.deptName && ` · ${sim.deptName}`}
                                                            </p>
                                                        )}
                                                    </div>
                                                    <div className="text-right">
                                                        {sim.managerName && (
                                                            <p className="text-xs text-gray-400">담당: {sim.managerName}</p>
                                                        )}
                                                        <span className="inline-block mt-2 px-3 py-1 bg-blue-600 text-white text-xs font-semibold rounded-full group-hover:bg-blue-700 transition-colors">
                                                            예약하기 →
                                                        </span>
                                                    </div>
                                                </div>
                                            </Link>
                                        </li>
                                    ))}
                                </ul>
                            )}
                        </div>
                    </>
                )}
            </div>
        </div>
    );
}
