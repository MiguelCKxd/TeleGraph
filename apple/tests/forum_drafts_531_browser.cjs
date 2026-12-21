// Real Web UI, with slow pages held by the local synthetic forum server.
const assert = require('node:assert/strict');
const verify = require('./style_53_fixture.cjs');
const topic = {id: 14, title: 'Topic', can_send: true, draft: 'snapshot', has_draft: true};
function response(name) {
  if (name === 'forum_topics') return {topics: [topic], next_cursor: null};
  if (name === 'forum_open') return {topic, messages: [], outbox: [],
    draft: {text: 'snapshot', custom: [], formats: [], files: [], reply: null}};
}

verify(response, async ({page, controls}) => {
  async function during(method, start, text) {
    controls.delay = method;
    controls.resume = null;
    await page.evaluate(start);
    for (let n = 0; n < 100 && !controls.resume; n++) await new Promise(resolve => setTimeout(resolve, 20));
    assert.ok(controls.resume, 'No request for ' + method);
    await page.evaluate(value => window.topicDraft({text: value}), text);
    controls.delay = null;
    controls.resume();
    await page.evaluate(async () => {await window.pending;});
  }
  await page.evaluate(() => {
    window.chat = {id: -810, name: 'Forum', kind: 'group', forum: true};
    window.topicDraft = (values = {}, extra = {}) => EVENTS.draft({
      account: state.account, peer: -810, thread_root: 14, ...extra, record: {...emptyDraft(), ...values}});
  });
  await during('forum_topics', () => {window.pending = openForumList(window.chat, false);}, 'fresh');
  const row = () => page.evaluate(() => state.open.forumList.topics[0].draft);
  const results = [await row()];
  await during('forum_topics', () => {window.pending = state.open.refreshTopics();}, '');
  results.push(await row(), await page.locator('#topic-draft-14').isHidden());
  await page.evaluate(async () => {await state.open.refreshTopics();});
  results.push(await row());
  await during('forum_open', () => {window.pending = openForumTopic(window.chat, {id:14}, false);}, 'latest');
  const field = page.locator('#field');
  results.push(await field.inputValue());
  await page.evaluate(() => {
    window.topicDraft({text: 'keep'});
    window.topicDraft({text: undefined});
  });
  results.push(await field.inputValue());
  await page.evaluate(() => {
    window.topicDraft({text: 'foreign'}, {account: 'b'});
    window.topicDraft({text: 'invalid'}, {thread_root: '14'});
  });
  results.push(await field.inputValue(), await page.evaluate(() => state.drafts['-810/14'].text));
  await page.evaluate(() => window.topicDraft({text: ''}));
  results.push(await field.inputValue());
  assert.deepEqual(results, ['fresh', '', true, 'snapshot', 'latest', 'keep', 'keep', 'keep', '']);
});
