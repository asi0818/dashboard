import clsx from 'clsx';

import { useSearch, useParams, Link, useNavigate } from '@tanstack/react-router';
import { useEffect, useState, useCallback } from 'react';

import { Body, Navigator, Timeslots, BookingForm } from '~/components/calendar'
import { getCalendarDays } from '~/libs/utils';
import { useCalendarEvent, useSimulatorCalendar } from '~/hooks/useCalendarEvent';
import { useCalendarNavigation } from '~/hooks/useCalendarNavigation';
import { useCalendarDateSelection } from '~/hooks/useCalendarDateSelection';
import { useTimeslots } from '~/hooks/useTimeslots';
import { ITimeSlot } from '~/types/timeslot';
import { useBookings } from '~/hooks/useBookings';

// import './calendar.less';
import { useAuth } from '~/hooks/useAuth';

const API_URL = import.meta.env.VITE_API_URL ?? 'https://www.aqup.kr:8000';

function Calendar({ baseDate }: { baseDate?: Date }) {
    const navigate = useNavigate();
    const { year, month } = useSearch({ from: '/calendar/$slug' });
    const { slug } = useParams({ from: '/calendar/$slug' });
    
    const isSim = /^\d+$/.test(slug);
    const simId = isSim ? parseInt(slug, 10) : undefined;
    
    console.log('[DEBUG] Calendar Render - slug:', slug, 'isSim:', isSim, 'simId:', simId);
    
    // Fetch Data
    // 1. Legacy Host Calendar
    const { 
        data: legacyCalendar, 
        isLoading: isLegacyLoading, 
        error: legacyError 
    } = useCalendarEvent(isSim ? '' : slug); // enabled check inside hook handles empty string
    
    // 2. Simulator Calendar
    const { 
        data: simCalendarData, 
        isLoading: isSimLoading, 
        error: simError 
    } = useSimulatorCalendar(simId || 0); // enabled check inside hook handles 0
    
    // Unified Data
    const calendar = isSim ? simCalendarData?.calendar : legacyCalendar;
    // const simulator = isSim ? simCalendarData?.simulator : null; 
    
    const isLoading = isSim ? isSimLoading : isLegacyLoading;
    const error = isSim ? simError : legacyError;
    
    const [selectedDate, setSelectedDate] = useState<Date | null>(null);
    const [selectedTimeslot, setSelectedTimeslot] = useState<ITimeSlot | null>(null);

    const auth = useAuth();
    
    const referenceDate = new Date(Number(year), Number(month) - 1, 1);
    
    // Pass simId to hooks
    const { data: timeslots = [] } = useTimeslots(slug, referenceDate, simId);
    const { data: bookingsApi = [], refetch: refetchBookings } = useBookings(slug, referenceDate, simId);
    
    const { handlePrevious, handleNext } = useCalendarNavigation();
    const { handleSelectDay } = useCalendarDateSelection();

    const handleDaySelect = useCallback((date: Date | null) => {
        setSelectedDate(date);
        if (date) {
            handleSelectDay(slug, date, simId);
        }
    }, [slug, handleSelectDay]);

    const handleSelectTimeslot = (timeslot: ITimeSlot) => {
        setSelectedTimeslot(timeslot);
    };

    const handleBack = () => {
        setSelectedTimeslot(null);
    };

    const handleBookingCreated = () => {
        alert("예약이 완료되었습니다."); 
        setSelectedTimeslot(null);
        refetchBookings();
        navigate({ to: '/my-bookings' });
    };

    useEffect(() => {
        setSelectedDate(null);
    }, [year, month]);

    if (isLoading) {
        return (
            <div className="w-screen min-h-screen bg-white flex items-center justify-center">
                <div className="text-xl text-gray-600 font-semibold animate-pulse">
                    캘린더 데이터를 불러오는 중입니다...
                </div>
            </div>
        );
    }

    if (error || !calendar) {
         return (
            <div className="w-screen min-h-screen bg-white flex items-center justify-center p-8">
                <div className="max-w-md w-full bg-white border border-red-200 rounded-lg shadow-lg p-6 text-center">
                    <h2 className="text-xl font-bold text-red-600 mb-2">오류 발생</h2>
                    <p className="text-gray-700 mb-4">{error?.message || "캘린더 정보를 찾을 수 없습니다."}</p>
                    <Link to="/" className="inline-block bg-gray-600 text-white px-4 py-2 rounded hover:bg-gray-700">
                        목록으로 돌아가기
                    </Link>
                </div>
            </div>
        );
    }

    return (
        <div className="w-screen min-h-screen bg-white flex items-center justify-center p-8">
            {auth.isError && (
                <div className="fixed top-4 right-4 bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded z-50" role="alert">
                    <strong className="font-bold">인증 오류: </strong>
                    <span className="block sm:inline">{auth.error?.message}</span>
                </div>
            )}

            <div className={clsx(
                "bg-white rounded-2xl shadow-2xl border border-gray-200 w-full h-[750px] flex flex-row overflow-hidden transition-all duration-500 ease-in-out",
                (selectedDate && !selectedTimeslot) ? "max-w-6xl" : "max-w-4xl"
            )}>
                {/* Left Sidebar */}
                <div className={clsx(
                    "p-8 flex flex-col bg-white border-r transition-all duration-500 ease-in-out",
                    selectedDate ? "w-1/4" : "w-1/3"
                )}>
                    <Link to='/' className="mb-8 w-10 h-10 flex items-center justify-center rounded-full hover:bg-gray-100 border border-gray-200 text-gray-600 transition-colors">
                        ←
                    </Link>
                    
                    <div className="mb-2 text-gray-500 font-medium">{calendar.com_name} / {calendar.dept_name}</div>
                    <h1 className="text-2xl font-bold text-gray-900 mb-6">{calendar.display_name || slug} 예약 <span className="text-sm text-gray-300 font-normal">(v1.1.0)</span></h1>
                    
                    <div className="flex flex-col gap-4 text-gray-600">
                        <div className="flex items-center gap-3">
                            <svg className="w-5 h-5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"></path></svg>
                            <span className="font-medium">{calendar.duration || 60} min</span>
                        </div>
                        <div className="flex items-center gap-3">
                            <svg className="w-5 h-5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 5a2 2 0 012-2h3.28a1 1 0 01.948.684l1.498 4.493a1 1 0 01-.502 1.21l-2.257 1.13a11.042 11.042 0 005.516 5.516l1.13-2.257a1 1 0 011.21-.502l4.493 1.498a1 1 0 01.684.949V19a2 2 0 01-2 2h-1C9.716 21 3 14.284 3 6V5z"></path></svg>
                            <span className="font-medium">Web Booking</span>
                        </div>
                    </div>

                    <div className="mt-auto pt-8">
                        <Link to='/my-bookings' className="text-sm text-blue-600 hover:underline">내 예약 목록 보기</Link>
                    </div>
                </div>

                {/* Right Content */}
                <div className={clsx(
                    "p-8 relative transition-all duration-500 ease-in-out",
                    selectedDate ? "w-3/4" : "w-2/3"
                )}>
                    {!selectedTimeslot ? (
                        <div className="h-full flex flex-col">
                            <h2 className="text-xl font-bold text-gray-900 mb-6">예약 일자 및 시간 선택</h2>
                            
                            <div className="flex flex-row gap-8 h-full">
                                <div className="flex-1 flex flex-col">
                                    <Navigator
                                        slug={slug}
                                        year={year}
                                        month={month}
                                        baseDate={baseDate}
                                        onPrevious={handlePrevious}
                                        onNext={handleNext}
                                    />
                                    <div className="mt-4 flex-1">
                                        <Body
                                            year={year}
                                            month={month}
                                            days={getCalendarDays(new Date(year, month - 1))}
                                            baseDate={baseDate}
                                            timeslots={timeslots}
                                            bookings={bookingsApi}
                                            onSelectDay={handleDaySelect}
                                        />
                                    </div>
                                </div>
                                <div className={clsx(
                                    "flex-shrink-0 border-l transition-all duration-500 ease-in-out overflow-hidden",
                                    selectedDate ? "w-64 opacity-100 pl-8 pt-12" : "w-0 opacity-0 p-0 border-none"
                                )}>
                                    <Timeslots
                                        timeslots={timeslots}
                                        bookings={bookingsApi}
                                        baseDate={selectedDate}
                                        onSelectTimeslot={handleSelectTimeslot}
                                        duration={calendar.duration || 60}
                                    />
                                </div>
                            </div>
                        </div>
                    ) : (
                        <div className="h-full overflow-y-auto">
                            <div className="mb-4">
                                <button onClick={handleBack} className="text-sm text-blue-600 hover:underline mb-2">← Back to Calendar</button>
                                <h2 className="text-xl font-bold text-gray-900">Enter Details</h2>
                            </div>
                            <BookingForm
                                slug={slug}
                                simId={simId} // Pass simId
                                calendar={calendar}
                                timeSlotId={selectedTimeslot.id}
                                when={selectedDate!}
                                onBack={handleBack}
                                onCreated={handleBookingCreated}
                            />
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
export default Calendar;

