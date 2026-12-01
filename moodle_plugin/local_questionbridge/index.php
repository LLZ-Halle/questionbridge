<?php
require_once(__DIR__ . '/../../config.php');

use local_questionbridge\converter;

require_login();
$context = context_system::instance();
require_capability('local/questionbridge:convert', $context);

$PAGE->set_url(new moodle_url('/local/questionbridge/index.php'));
$PAGE->set_context($context);
$PAGE->set_title(get_string('pluginname', 'local_questionbridge'));
$PAGE->set_heading(get_string('pluginname', 'local_questionbridge'));

$error = '';
$log = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    require_sesskey();
    $file = $_FILES['qbfile'] ?? null;
    if (!$file || $file['error'] !== UPLOAD_ERR_OK) {
        $code = $file['error'] ?? -1;
        $error = "Upload failed (PHP error code $code). Code 1 or 2 means the file exceeds the PHP upload limit.";
    } else {
        $ext = strtolower(pathinfo($file['name'], PATHINFO_EXTENSION));
        if (!in_array($ext, ['zip', 'xml'], true)) {
            $error = 'Only .zip or .xml files are accepted.';
        } else {
            $dir = make_request_directory();
            $src = "$dir/input.$ext";
            $dst = "$dir/output.xml";
            move_uploaded_file($file['tmp_name'], $src);
            [$code, $out, $err] = converter::run($src, $dst);
            if ($code === 0 && is_file($dst)) {
                $name = clean_filename(pathinfo($file['name'], PATHINFO_FILENAME)) . '-moodle.xml';
                header('Content-Type: application/xml; charset=utf-8');
                header('Content-Disposition: attachment; filename="' . $name . '"');
                header('Content-Length: ' . filesize($dst));
                readfile($dst);
                die();
            }
            $error = "Converter exit code: $code";
            $log = trim($out . "\n" . $err);
        }
    }
}

echo $OUTPUT->header();
if ($error !== '') {
    echo $OUTPUT->notification(s($error), 'error');
    if ($log !== '') {
        echo html_writer::tag('pre', s($log));
    }
}
echo '<p>Upload an ILIAS question export (.zip, or the qti .xml file). You get Moodle XML back.</p>';
echo '<form method="post" enctype="multipart/form-data">';
echo '<input type="hidden" name="sesskey" value="' . sesskey() . '">';
echo '<input type="file" name="qbfile" accept=".zip,.xml" required> ';
echo '<button type="submit" class="btn btn-primary">Convert</button>';
echo '</form>';
echo $OUTPUT->footer();
