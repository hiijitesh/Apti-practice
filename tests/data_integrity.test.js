const { test, describe } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

describe('Data Integrity Tests', () => {
  const rootDir = path.resolve(__dirname, '..');
  const questionsPath = path.join(rootDir, 'public', 'data', 'questions.json');

  test('questions.json exists in public/data/ as single source of truth', () => {
    assert.ok(fs.existsSync(questionsPath), 'public/data/questions.json should exist');
  });

  test('questions file contains 3258 questions with unique IDs', () => {
    const questions = JSON.parse(fs.readFileSync(questionsPath, 'utf8'));

    assert.equal(questions.length, 3258, 'Questions file should contain 3258 questions');

    const questionIds = new Set(questions.map(q => q.id));
    assert.equal(questionIds.size, 3258, 'All question IDs must be unique');
  });

  test('every question adheres strictly to CBT schema', () => {
    const questions = JSON.parse(fs.readFileSync(questionsPath, 'utf8'));
    const validSubjects = new Set(['Quantitative Aptitude', 'General Science']);
    const validSubSubjects = new Set(['Quantitative Aptitude', 'Biology', 'Chemistry', 'Physics']);

    questions.forEach((q, idx) => {
      assert.ok(typeof q.id === 'string' && q.id.length > 0, `Question #${idx} missing valid id`);
      assert.ok(typeof q.chapter === 'string' && q.chapter.trim().length > 0, `Question #${idx} missing chapter`);
      assert.ok(validSubjects.has(q.subject), `Question #${idx} invalid subject: ${q.subject}`);
      assert.ok(validSubSubjects.has(q.subSubject), `Question #${idx} invalid subSubject: ${q.subSubject}`);
      assert.ok(typeof q.question === 'string' && q.question.trim().length > 0, `Question #${idx} empty question text`);
      assert.ok(Array.isArray(q.options), `Question #${idx} options must be an array`);
      assert.equal(q.options.length, 4, `Question #${idx} must have exactly 4 options`);
      q.options.forEach((opt, optIdx) => {
        assert.ok(typeof opt === 'string' && opt.trim().length > 0, `Question #${idx} option #${optIdx} is empty`);
      });
      assert.ok(Number.isInteger(q.correctAnswer), `Question #${idx} correctAnswer must be an integer`);
      assert.ok(q.correctAnswer >= 0 && q.correctAnswer <= 3, `Question #${idx} correctAnswer out of range: ${q.correctAnswer}`);
      assert.ok(typeof q.explanation === 'string', `Question #${idx} explanation must be a string`);
    });
  });

  test('subject distribution: 1344 Aptitude and 1914 Science across 56 chapters', () => {
    const questions = JSON.parse(fs.readFileSync(questionsPath, 'utf8'));
    const apti = questions.filter(q => q.subject === 'Quantitative Aptitude');
    const science = questions.filter(q => q.subject === 'General Science');

    assert.equal(apti.length, 1344, 'Quantitative Aptitude must have 1344 questions');
    assert.equal(science.length, 1914, 'General Science must have 1914 questions');

    const chapters = new Set(questions.map(q => q.chapter));
    assert.equal(chapters.size, 56, 'Total unique chapters must be 56');

    const aptiChapters = new Set(apti.map(q => q.chapter));
    const sciChapters = new Set(science.map(q => q.chapter));
    assert.equal(aptiChapters.size, 17, 'Aptitude must have 17 chapters');
    assert.equal(sciChapters.size, 39, 'General Science must have 39 chapters');
  });

  test('diagrams are attached to questions and existing png files', () => {
    const questions = JSON.parse(fs.readFileSync(questionsPath, 'utf8'));
    const withDiagram = questions.filter(q => q.diagram && q.diagram.trim().length > 0);

    assert.ok(withDiagram.length >= 20, `Should have at least 20 questions with diagrams (found ${withDiagram.length})`);
    withDiagram.forEach(q => {
      assert.ok(/^data\/diagrams\/[\w.-]+\.png$/.test(q.diagram) && require('fs').existsSync(require('path').join(__dirname, '..', 'public', q.diagram)), `Diagram for ${q.id} must point to an existing PNG in public/data/diagrams`);
    });
  });

  test('zero duplicate question stems across all 56 chapters', () => {
    const questions = JSON.parse(fs.readFileSync(questionsPath, 'utf8'));
    const chapters = [...new Set(questions.map(q => q.chapter))];
    chapters.forEach(ch => {
      const chQuestions = questions.filter(q => q.chapter === ch);
      const stemCounts = {};
      chQuestions.forEach(q => {
        // Generic stems like "Select the INCORRECT pair." repeat with different options; those are distinct questions.
        const cleanStem = [q.question, ...q.options].join('|').toLowerCase().replace(/[^a-z0-9|]/g, '');
        stemCounts[cleanStem] = (stemCounts[cleanStem] || 0) + 1;
      });
      const duplicates = Object.entries(stemCounts).filter(([_, count]) => count > 1);
      assert.equal(
        duplicates.length,
        0,
        `Chapter "${ch}" has duplicate questions: ${JSON.stringify(duplicates)}`
      );
    });
  });

  test('every question names its source PDF and carries a PDF check result', () => {
    const files = ['questions.json', 'rk_ranjan_questions.json'];
    files.forEach(f => {
      const qs = JSON.parse(fs.readFileSync(path.join(rootDir, 'public', 'data', f), 'utf8'));
      qs.forEach(q => {
        assert.ok(q.source && q.source.file, `${q.id} must have source.file`);
        assert.ok(q.check && typeof q.check.text === 'boolean' && typeof q.check.options === 'boolean', `${q.id} must have check.text/check.options from scripts/verify_against_pdfs.py`);
      });
    });
  });

  test('every slide image exists and matches its question\'s source page', () => {
    const qs = JSON.parse(fs.readFileSync(questionsPath, 'utf8'));
    qs.filter(q => q.source && q.source.slide).forEach(q => {
      assert.ok(q.source.slide.endsWith(`-p${q.source.page}.webp`), `${q.id}: slide ${q.source.slide} does not match page ${q.source.page}`);
      assert.ok(fs.existsSync(path.join(rootDir, 'public', q.source.slide)), `${q.id}: missing ${q.source.slide}`);
    });
  });
});
