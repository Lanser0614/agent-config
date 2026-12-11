<?php

declare(strict_types=1);

use Illuminate\Database\DatabaseTransactionsManager;
use Illuminate\Database\SQLiteConnection;

require $argv[1];
require $argv[2] . '/OrderWriter.php';

function same(mixed $actual, mixed $expected, string $message): void
{
    if ($actual !== $expected) {
        throw new RuntimeException($message);
    }
}

$database = new SQLiteConnection(new PDO('sqlite::memory:'), ':memory:', '', ['name' => 'fixture']);
$database->setTransactionManager(new DatabaseTransactionsManager());
$database->statement('create table orders (id integer primary key)');
$sent = [];
$levels = [];
$writer = new OrderWriter($database, function (int $id) use ($database, &$sent, &$levels): void {
    $sent[] = $id;
    $levels[] = $database->transactionLevel();
});

$database->beginTransaction();
$writer->create(1);
same($sent, [], 'job dispatched before outer commit');
$database->rollBack();
same($sent, [], 'rolled back order dispatched');
same($database->table('orders')->count(), 0, 'rolled back order persisted');

$database->beginTransaction();
$writer->create(2);
same($sent, [], 'job dispatched before successful outer commit');
$database->commit();
same($sent, [2], 'successful order must dispatch once');
same($levels, [0], 'dispatch ran with a transaction still open');
same($database->table('orders')->where('id', 2)->count(), 1, 'successful order not persisted');
echo "Laravel commit and rollback checks passed\n";
