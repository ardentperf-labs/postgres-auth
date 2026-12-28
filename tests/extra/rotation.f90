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
  type(c_ptr) :: held(2)
  integer :: i, config, n
  character(:), allocatable :: path, url
  call get_environment_variable("DATABASE_URL_FILE",length=n)
  allocate(character(n) :: path)
  call get_environment_variable("DATABASE_URL_FILE",path)
  open(newunit=config,file=path,status="old",access="stream",form="unformatted")
  inquire(unit=config,size=n)
  allocate(character(n) :: url)
  read(config) url
  close(config)
  do i=1,2
    held(i)=connectdb(trim(url)//c_null_char)
    print *,pid(held(i))
    flush(output_unit)
    read(*,*)
  end do
  do i=1,2
    call finish(held(i))
  end do
end program
