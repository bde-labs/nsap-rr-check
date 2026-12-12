import os
import sys
import tempfile
import unittest

from nsap_rr_check.cli import classify
from nsap_rr_check.hygiene import project_tree_problem


def run_cli(args, module='nsap_rr_check'):
    out_read, out_write = os.pipe()
    err_read, err_write = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(out_read)
        os.close(err_read)
        os.dup2(out_write, 1)
        os.dup2(err_write, 2)
        os.close(out_write)
        os.close(err_write)
        os.execv(sys.executable, [sys.executable, '-B', '-m', module] + args)
    os.close(out_write)
    os.close(err_write)
    stdout = os.read(out_read, 8192).decode('utf-8')
    stderr = os.read(err_read, 8192).decode('utf-8')
    os.close(out_read)
    os.close(err_read)
    _, status = os.waitpid(pid, 0)
    return os.waitstatus_to_exitcode(status), stdout, stderr


class ClassifierTests(unittest.TestCase):
    def check_cases(self, values, expected):
        for value in values:
            with self.subTest(value=value[:40]):
                data = value.encode('utf-8') if isinstance(value, str) else value
                stdout = CaptureStream()
                stderr = CaptureStream()
                original_stdout, original_stderr = sys.stdout, sys.stderr
                try:
                    sys.stdout, sys.stderr = stdout, stderr
                    result = classify(data)
                finally:
                    sys.stdout, sys.stderr = original_stdout, original_stderr
                self.assertEqual(result, expected)
                self.assertEqual(stdout.text, '')
                self.assertEqual(stderr.text, '')


class CaptureStream:
    def __init__(self):
        self.text = ''

    def write(self, text):
        self.text += text

    def flush(self):
        pass


def add_case(name, values, output):
    def test(self):
        code = 0 if output.startswith('nsap:') else 1
        self.check_cases(values, (code, output))
    setattr(ClassifierTests, 'test_' + name, test)


cases = {
    'clean_without_type_word': (['0xa1b2.c3d4\n'], 'nsap:a1b2c3d4'),
    'clean_empty_hex': (['0x'], 'nsap:'),
    'clean_empty_with_type': (['NSAP 0x\n'], 'nsap:'),
    'clean_only_dots': (['0x...\n'], 'nsap:'),
    'clean_edge_dots': (['0x..ab..\n'], 'nsap:ab'),
    'clean_uppercase_hex': (['0xAB.cD'], 'nsap:abcd'),
    'clean_type_case_and_tab': (['nSaP\t0xAb\n'], 'nsap:ab'),
    'clean_repeated_spaces': (['  NSAP   0xab  \n'], 'nsap:ab'),
    'clean_no_trailing_lf': (['NSAP 0xab'], 'nsap:ab'),
    'clean_twenty_octets': (['0x' + 'cd' * 20], 'nsap:' + 'cd' * 20),
    'clean_twenty_one_octets': (['0x' + 'ab' * 21], 'nsap:' + 'ab' * 21),
    'clean_max_even_no_lf': (['0x' + 'a' * 2046], 'nsap:' + 'a' * 2046),
    'clean_max_even_with_lf': (['0x' + 'a' * 2044 + '\n'], 'nsap:' + 'a' * 2044),
    'bad_shape_lone_type': (['NSAP', 'NSAP\n'], 'error bad-shape'),
    'bad_shape_two_values': (['0xab 0xcd\n'], 'error bad-shape'),
    'bad_shape_extra_token': (['NSAP 0xab extra\n'], 'error bad-shape'),
    'bad_shape_empty': (['', '   \n', '\n'], 'error bad-shape'),
    'bad_shape_parentheses': (['(NSAP 0xab)\n', 'NSAP 0xab)\n'], 'error bad-shape'),
    'bad_shape_semicolon': (['NSAP; 0xab\n', ';PTR 0xab\n'], 'error bad-shape'),
    'bad_shape_paren_inside_hex': (['0xab(cd\n'], 'error bad-shape'),
    'bad_shape_digit_glued_type': (['NSAP1 0xab\n', '1NSAP 0xab\n'], 'error bad-shape'),
    'bad_shape_hyphenated_with_value': (['NSAP-PTR 0xab\n'], 'error bad-shape'),
    'bad_type_ptr': (['PTR 0xa1b2\n'], 'error bad-type'),
    'bad_type_lone_a': (['A\n'], 'error bad-type'),
    'bad_type_foo': (['FOO\n'], 'error bad-type'),
    'bad_type_nsapptr': (['NSAPPTR 0xab\n'], 'error bad-type'),
    'bad_type_before_extra_token': (['FOO 0xab extra\n'], 'error bad-type'),
    'bad_type_soa': (['SOA 0xab\n', 'IN 0xab'], 'error bad-type'),
    'bad_prefix_uppercase_x': (['NSAP 0Xaa\n', '0Xa\n'], 'error bad-prefix'),
    'bad_prefix_dot_before': (['.0xab\n'], 'error bad-prefix'),
    'bad_prefix_double_zero': (['00xab\n'], 'error bad-prefix'),
    'bad_prefix_second_nsap': (['NSAP NSAP\n'], 'error bad-prefix'),
    'bad_prefix_quoted': (['"0xab"\n'], 'error bad-prefix'),
    'bad_prefix_glued_type': (['NSAP0xab\n'], 'error bad-prefix'),
    'bad_prefix_nsap1_alone': (['NSAP1\n'], 'error bad-prefix'),
    'bad_prefix_hyphenated_alone': (['NSAP-PTR\n'], 'error bad-prefix'),
    'bad_prefix_vertical_tab_glue': (['NSAP' + chr(11) + '0xab\n'], 'error bad-prefix'),
    'bad_prefix_form_feed_glue': (['NSAP' + chr(12) + '0xab\n'], 'error bad-prefix'),
    'bad_prefix_nbsp_glue': (['NSAP' + chr(160) + '0xab\n'], 'error bad-prefix'),
    'bad_prefix_line_separator_glue': (['NSAP' + chr(0x2028) + '0xab\n'], 'error bad-prefix'),
    'bad_prefix_bom': ([bytes([239, 187, 191]) + b'0xab\n'], 'error bad-prefix'),
    'bad_digit_x': (['0xx\n', '0xX\n'], 'error bad-digit'),
    'bad_digit_g': (['0xag\n', '0xg\n'], 'error bad-digit'),
    'bad_digit_comma': (['0xab,cd\n'], 'error bad-digit'),
    'bad_digit_hyphen': (['0xab-cd\n'], 'error bad-digit'),
    'bad_digit_quote': (['0xab"cd\n'], 'error bad-digit'),
    'bad_digit_backslash': (['0xab' + chr(92) + 'cd\n'], 'error bad-digit'),
    'bad_digit_non_ascii': (['0xab' + chr(0xe9) + '\n'], 'error bad-digit'),
    'bad_digit_fullwidth': (['0xab' + chr(0xff11) + '\n'], 'error bad-digit'),
    'bad_digit_vertical_tab_inside': (['0xab' + chr(11) + 'cd\n'] + ['0xab' + chr(c) + '\n' for c in (12, 160, 0x2028)], 'error bad-digit'),
    'bad_length_odd': (['0xa\n', '0xf\n', '0xF\n'], 'error bad-length'),
    'bad_length_odd_dots': (['0xa.b.c\n'], 'error bad-length'),
    'bad_length_near_cap': (['0x' + 'a' * 2045], 'error bad-length'),
    'even_dots_pass': (['0xa.b\n'], 'nsap:ab'),
    'too_large_before_encoding': ([bytes(2049)], 'error too-large'),
    'too_large_before_shape': ([b'(' + b'A' * 2048], 'error too-large'),
    'too_large_with_lf': (['0x' + 'a' * 2046 + '\n'], 'error too-large'),
    'bad_encoding_nul': ([b'0xab' + bytes([0]) + b'cd'], 'error bad-encoding'),
    'bad_encoding_before_shape': ([bytes([0]) + b'('], 'error bad-encoding'),
    'bad_encoding_non_utf8': ([bytes([255])], 'error bad-encoding'),
    'extra_line_crlf': (['NSAP 0xab' + chr(13) + '\n'], 'error extra-line'),
    'extra_line_cr_only': (['NSAP 0xab' + chr(13)], 'error extra-line'),
    'extra_line_two_lf': (['NSAP 0xab\n\n'], 'error extra-line'),
    'extra_line_lf_not_last': (['NSAP\n0xab'], 'error extra-line'),
    'extra_line_before_shape': (['(' + chr(13)], 'error extra-line'),
    'no_input_echo': (['NSAP 0xMARKER\n'], 'error bad-digit'),
    'one_octet': (['0x00\n'], 'nsap:00'),
}
for name, (values, output) in cases.items():
    add_case(name, values, output)


class CliTests(unittest.TestCase):
    def test_clean_sample(self):
        self.assertEqual(run_cli(['samples/clean.txt']), (0, 'nsap:a1b2c3d4\n', ''))

    def test_failing_sample(self):
        self.assertEqual(run_cli(['samples/failing.txt']), (1, 'error bad-length\n', ''))

    def test_bad_type_letter_cap(self):
        self.assertEqual(run_cli(['samples/letter-cap.txt']), (1, 'error bad-type\n', ''))

    def test_too_large_sample(self):
        self.assertEqual(run_cli(['samples/too-large.txt']), (1, 'error too-large\n', ''))

    def test_help_short(self):
        self.assertEqual(run_cli(['-h']), (0, 'usage: nsap-rr-check <file>\n', ''))

    def test_help_long(self):
        self.assertEqual(run_cli(['--help']), (0, 'usage: nsap-rr-check <file>\n', ''))

    def assert_usage(self, args):
        self.assertEqual(run_cli(args), (2, '', 'nsap-rr-check: usage error\n'))

    def test_usage_no_args(self):
        self.assert_usage([])

    def test_usage_two_paths(self):
        self.assert_usage(['one', 'two'])

    def test_usage_unknown_flag(self):
        self.assert_usage(['--nope'])

    def test_usage_dash(self):
        self.assert_usage(['-'])

    def test_usage_help_with_path(self):
        self.assert_usage(['-h', 'missing'])

    def test_usage_newline_in_flag(self):
        self.assert_usage(['--bad\narg'])

    def test_unreadable_missing(self):
        self.assertEqual(run_cli(['missing-file']), (2, '', 'nsap-rr-check: unreadable\n'))
        self.assertEqual(run_cli(['missing\nfile']), (2, '', 'nsap-rr-check: unreadable\n'))

    def test_unreadable_directory(self):
        self.assertEqual(run_cli(['.']), (2, '', 'nsap-rr-check: unreadable\n'))

    def test_module_package(self):
        self.assertEqual(run_cli(['samples/clean.txt'], 'nsap_rr_check'), (0, 'nsap:a1b2c3d4\n', ''))

    def test_module_cli(self):
        self.assertEqual(run_cli(['samples/clean.txt'], 'nsap_rr_check.cli'), (0, 'nsap:a1b2c3d4\n', ''))


class TreeTests(unittest.TestCase):
    def test_project_tree_is_clean(self):
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        self.assertIsNone(project_tree_problem(root))

    def test_git_directory_nul_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            git_dir = os.path.join(tmp, '.git')
            os.mkdir(git_dir)
            with open(os.path.join(git_dir, 'index'), 'wb') as index:
                index.write(b'\0')
            with open(os.path.join(tmp, 'README.md'), 'w', encoding='utf-8') as readme:
                readme.write('ok\n')
            self.assertIsNone(project_tree_problem(tmp))

    def test_git_file_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, '.git'), 'w', encoding='utf-8') as gitfile:
                gitfile.write('gitdir: ../other\n')
            with open(os.path.join(tmp, 'README.md'), 'w', encoding='utf-8') as readme:
                readme.write('ok\n')
            self.assertIsNone(project_tree_problem(tmp))

    def test_project_file_nul_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, 'bad.txt'), 'wb') as bad:
                bad.write(b'a\0b')
            self.assertEqual(project_tree_problem(tmp), 'NUL in: bad.txt')

    def test_git_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, 'outside')
            os.mkdir(target)
            os.symlink(target, os.path.join(tmp, '.git'), target_is_directory=True)
            self.assertEqual(project_tree_problem(tmp), 'forbidden artifact: .git')
