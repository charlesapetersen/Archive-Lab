/// Whether Processing ▸ Stop Processing (⌘.) stops the Process Files run (W40.verify-proc-files-spread-stop, S-393).
/// Stop stands down under another sheet or alert, so it never takes an answer from under it, and while a field is
/// edited. A sheet that is this run's own facing-page question is the exception: there Stop ends the run without
/// choosing and keeps the run's saved progress.
enum ProcessFilesStopPolicy {
    static func answersStop(isActive: Bool, canStop: Bool, runQuestionIsUp: Bool,
                            isEditingText: Bool, sheetIsUp: Bool) -> Bool {
        guard isActive, canStop else { return false }
        return runQuestionIsUp || (!isEditingText && !sheetIsUp)
    }
}
