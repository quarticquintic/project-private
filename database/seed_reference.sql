-- =====================================================================
-- seed_reference.sql: fixed lookup data for Beacon (run after schema.sql)
-- Matches schema v3.
-- Values marked PROVISIONAL are inferred from the 21.09.2026 spreadsheet
-- and must be confirmed with the second client.
-- =====================================================================

PRAGMA foreign_keys = ON;

-- The school's three values. max_score 3 => session total out of 9.
INSERT INTO behaviour_criteria (name, max_score, display_order) VALUES
    ('Stay Safe',      3, 1),
    ('Show Respect',   3, 2),
    ('Be Responsible', 3, 3);

-- Sessions as they appear across the top of each daily sheet.
-- CONFIRMED: 7 scored sessions a day (the "6 per day" in the notes was out of date).
INSERT INTO periods (name, display_order) VALUES
    ('House Activity', 1),
    ('L1',             2),
    ('L2',             3),
    ('DEAR',           4),
    ('L3',             5),
    ('L4',             6),
    ('L5',             7);

-- Groups from the spreadsheet.
INSERT INTO teaching_groups (name, display_order) VALUES
    ('Lianas', 1), ('Trees', 2), ('Bryo''s', 3), ('Brazil', 4), ('Orchids', 5),
    ('Ferns', 6), ('Kapok', 7), ('Fauna', 8), ('Nexus', 9);

-- Session statuses. Meanings checked against a sample spreadsheet:
--   counts as possible + marks given
--   Scored        yes  sum of the three values
--   DNA           yes  0   (in school, did not attend the session)
--   Absent        no   -
--   Not required  no   -   (part-time timetable)
--   AP            yes  full marks
--   Late          yes  0
--   Sent home     yes  0
--   Appointment   no   -
--   Rest day      no   -
-- colour_hex: statuses that do not count as possible are grey on the heatmap
-- ("no data"). NULL = colour by marks, so DNA/late/sent home show red (0 marks)
-- and AP shows green (full marks).
INSERT INTO session_statuses
    (code, label, counts_as_possible, awards_full_marks, needs_score, colour_hex, display_order) VALUES
    ('scored',       'Scored',                     1, 0, 1, NULL,      1),
    ('dna',          'Did not attend (in school)', 1, 0, 0, NULL,      2),
    ('absent',       'Absent',                     0, 0, 0, '#8B8D98', 3),
    ('not_required', 'Not required',               0, 0, 0, '#D9D9E0', 4),
    ('ap',           'Alternative provision',      1, 1, 0, NULL,      5),
    ('late',         'Late',                       1, 0, 0, NULL,      6),
    ('home',         'Sent home',                  1, 0, 0, NULL,      7),
    ('appointment',  'Appointment',                0, 0, 0, '#B9BBC6', 8),
    ('rest_day',     'Rest day',                   0, 0, 0, '#B9BBC6', 9);
-- STILL UNKNOWN (not seeded): LBtC, JR, "with Lucy", Skillsbuilder, English.

-- Heatmap bands. PROVISIONAL thresholds. Each band starts at min_percent and
-- runs up to the next band, so there are no gaps.
--   Red 0-49.9%   (0-4 out of 9)
--   Amber 50-84.9% (5-7 out of 9)
--   Green 85-100%  (8-9 out of 9)
INSERT INTO heatmap_bands (label, min_percent, colour_hex) VALUES
    ('Red',    0, '#E5484D'),
    ('Amber', 50, '#F5A524'),
    ('Green', 85, '#30A46C');

-- Reward tiers: UNKNOWN. Placeholders so the feature can be built and tested.
INSERT INTO reward_tiers (name, min_percent, description) VALUES
    ('Tier 3', 90, 'PLACEHOLDER: confirm with client'),
    ('Tier 2', 75, 'PLACEHOLDER: confirm with client'),
    ('Tier 1', 50, 'PLACEHOLDER: confirm with client');
