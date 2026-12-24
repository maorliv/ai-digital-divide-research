from app.modules.experiments import assignment, reads, service


def test_service_reexports_assignment_interface() -> None:
    assert service.get_assignment_preview is assignment.get_assignment_preview
    assert service.check_path_assignable is assignment.check_path_assignable
    assert service.commit_assignment is assignment.commit_assignment


def test_service_exports_the_read_functions() -> None:
    assert service.get_execution_path is reads.get_execution_path
