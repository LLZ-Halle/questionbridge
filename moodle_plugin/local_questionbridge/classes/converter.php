<?php
namespace local_questionbridge;

defined('MOODLE_INTERNAL') || die();

class converter {
    const PYTHON = '/usr/bin/python3.11';
    const SCRIPT = '/opt/questionbridge/questionbridge_v023.py';

    public static function run(string $source, string $dest): array {
        $spec = [0 => ['pipe', 'r'], 1 => ['pipe', 'w'], 2 => ['pipe', 'w']];
        $proc = proc_open([self::PYTHON, self::SCRIPT, $source, $dest], $spec, $pipes);
        if (!is_resource($proc)) {
            return [-1, '', 'proc_open failed'];
        }
        fclose($pipes[0]);
        $out = stream_get_contents($pipes[1]);
        $err = stream_get_contents($pipes[2]);
        fclose($pipes[1]);
        fclose($pipes[2]);
        return [proc_close($proc), $out, $err];
    }
}
