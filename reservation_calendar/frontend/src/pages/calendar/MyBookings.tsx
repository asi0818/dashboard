import clsx from 'clsx';
import { Link, useSearch } from '@tanstack/react-router';
import { useState, useEffect } from 'react';
import Pagination from '~/components/Pagination';
import { useMyBookings } from '~/hooks/useBookings';
import { useAuth } from '~/hooks/useAuth';

export default function MyBookings() {
    const { page, pageSize } = useSearch({ from: '/my-bookings' });
    const [currentPage, setCurrentPage] = useState<number>(page || 1);
    const { data: bookings, isLoading, error, refetch } = useMyBookings({ page: currentPage, pageSize: pageSize || 5 });
    const auth = useAuth();
    const user = auth.data;

    // Re-fetch when page changes
    useEffect(() => {
        refetch();
    }, [currentPage, refetch]);

    return (
        <div className="w-screen min-h-screen bg-white flex items-center justify-center p-8">
            <div className="bg-white rounded-2xl shadow-2xl border border-gray-200 w-full min-h-[600px] flex flex-row max-w-5xl overflow-hidden">
                {/* Left Sidebar */}
                <div className="w-1/3 p-8 flex flex-col bg-white border-r">
                    <Link 
                        to='/' 
                        className="mb-8 w-10 h-10 flex items-center justify-center rounded-full hover:bg-gray-100 border border-gray-200 text-gray-600 transition-colors"
                    >
                        ←
                    </Link>
                    
                    <div className="mb-2 text-gray-500 font-medium">
                        {user?.name || user?.email || 'User'}
                    </div>
                    <h1 className="text-2xl font-bold text-gray-900 mb-6">내 예약 목록</h1>
                    
                    <div className="flex flex-col gap-4 text-gray-600">
                        <p className="text-sm text-gray-400">
                            예약된 시뮬레이터 비행 일정을 확인하고 관리할 수 있습니다.
                        </p>
                    </div>

                    <div className="mt-auto pt-8">
                         <div className="flex items-center gap-3 text-sm text-gray-400">
                            <span className="w-2 h-2 rounded-full bg-green-500"></span>
                            <span>Confirmed</span>
                        </div>
                    </div>
                </div>

                {/* Right Content */}
                <div className="w-2/3 p-8 flex flex-col relative bg-gray-50">
                    <h2 className="text-xl font-bold text-gray-900 mb-6">예약 현황</h2>

                    {isLoading && (
                        <div className="flex-1 flex items-center justify-center text-gray-400">
                            로딩 중...
                        </div>
                    )}

                    {!!error && (
                        <div className="flex-1 flex flex-col items-center justify-center text-red-500 space-y-2">
                             <strong className="font-bold">오류 발생</strong>
                             <span className="text-sm">{error.message}</span>
                             <Link to="/login" className="text-blue-600 underline">로그인 다시 하기</Link>
                        </div>
                    )}

                    {!isLoading && !error && bookings?.bookings.length === 0 && (
                        <div className="flex-1 flex items-center justify-center text-gray-400">
                            예약 내역이 없습니다.
                        </div>
                    )}

                    <ul className="flex-1 overflow-y-auto space-y-3 pr-2">
                        {bookings?.bookings.map((booking) => {
                            const when = new Date(booking.when);
                            const dateStr = `${when.getFullYear()}.${String(when.getMonth() + 1).padStart(2, '0')}.${String(when.getDate()).padStart(2, '0')}`;
                            const timeStr = `${booking.timeSlot.startTime.slice(0, 5)} - ${booking.timeSlot.endTime.slice(0, 5)}`;

                            return (
                                <li key={booking.id}>
                                    <Link 
                                        to="/booking/$id" 
                                        params={{ id: booking.id }} 
                                        className="block bg-white border border-gray-200 rounded-xl p-4 hover:shadow-md hover:border-blue-300 transition-all group"
                                    >
                                        <div className="flex justify-between items-start mb-2">
                                            <div className="flex flex-col">
                                                {(() => {
                                                    console.log('[DEBUG] Rendering booking:', booking.id, booking.host);
                                                    return (
                                                        <span className="text-xs font-bold text-blue-600 tracking-wide uppercase mb-1">
                                                            {booking.host?.displayName ?? 'Simulator'}
                                                        </span>
                                                    );
                                                })()}
                                                <span className="text-lg font-bold text-gray-800 group-hover:text-blue-700 transition-colors">
                                                    {booking.topic}
                                                </span>
                                            </div>
                                            <div className="text-right">
                                                <span className="block text-sm font-semibold text-gray-900">{dateStr}</span>
                                                <span className="block text-xs text-gray-500">{timeStr}</span>
                                            </div>
                                        </div>
                                        <div className="text-sm text-gray-500 line-clamp-1">
                                            {booking.description || '내용 없음'}
                                        </div>
                                    </Link>
                                </li>
                            );
                        })}
                    </ul>

                    <div className="mt-6 pt-4 border-t border-gray-200">
                        <Pagination
                            page={currentPage}
                            pageSize={pageSize || 5}
                            totalCount={bookings?.totalCount || 0}
                            onPageChange={setCurrentPage}
                        />
                    </div>
                </div>
            </div>
        </div>
    );
}
