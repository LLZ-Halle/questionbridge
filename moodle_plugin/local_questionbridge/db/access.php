<?php
defined('MOODLE_INTERNAL') || die();
$capabilities = [
    'local/questionbridge:convert' => [
        'captype' => 'write',
        'contextlevel' => CONTEXT_SYSTEM,
        'archetypes' => ['manager' => CAP_ALLOW],
    ],
];
