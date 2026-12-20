program rotation
  use iso_c_binding
  use iso_fortran_env, only: output_unit
  implicit none
  interface
    function connectdb(url) bind(C,name="PQconnectdb")
      import
      character(kind=c_char) :: url(*)
      type(c_ptr) :: connectdb
    end function
    function pid(c) bind(C,name="PQbackendPID")
      import
      type(c_ptr), value :: c
      integer(c_int) :: pid
    end function
    subroutine finish(c) bind(C,name="PQfinish")
      import
      type(c_ptr), value :: c
    end subroutine
  end interface
  type(c_ptr) :: held(2),idle(2)
  integer :: i, count=0
  character(512) :: url
  character(3) :: direct
  call get_environment_variable("DIRECT",direct)
  call get_environment_variable("DATABASE_URL",url)
  do i=1,2
    if(direct=='yes') then
      held(i)=connectdb(trim(url)//c_null_char)
    else
      held(i)=borrow()
    end if
    print *,pid(held(i))
    flush(output_unit)
    read(*,*)
  end do
  do i=1,2
    count=count+1
    idle(count)=held(i)
  end do
  do i=1,count
    call finish(idle(i))
  end do
contains
  function borrow() result(c)
    type(c_ptr) :: c
    if(count==0) then
      c=connectdb(trim(url)//c_null_char)
    else
      c=idle(count)
      count=count-1
    end if
  end function
end program
