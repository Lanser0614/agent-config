require 'yaml'

dir = ARGV.fetch(0)
name = File.basename(dir)
begin
  text = File.read(File.join(dir, 'SKILL.md'), encoding: 'UTF-8')
  frontmatter = text[/\A---\r?\n(.*?)^---\r?$(?:\n|\z)/m, 1]
  raise ArgumentError, 'missing frontmatter delimiters' unless frontmatter

  fields = YAML.safe_load(frontmatter)
  mapping = Psych.parse(frontmatter)&.root
  raise ArgumentError, 'frontmatter must be a YAML mapping' unless fields.is_a?(Hash) && mapping.is_a?(Psych::Nodes::Mapping)

  keys = mapping.children.each_slice(2).map do |key, _|
    raise ArgumentError, 'frontmatter keys must be scalar' unless key.is_a?(Psych::Nodes::Scalar)
    key.value
  end
  raise ArgumentError, 'duplicate YAML keys' unless keys.uniq == keys
  unless fields['name'] == name && name.match?(/\A[a-z0-9]+(?:-[a-z0-9]+)*\z/) && name.length <= 64
    raise ArgumentError, 'invalid skill name or directory mismatch'
  end

  description = fields['description']
  unless description.is_a?(String) && !description.strip.empty? && description.length <= 1024
    raise ArgumentError, 'description must be a nonempty string of at most 1024 characters'
  end
rescue SystemCallError, Psych::Exception, ArgumentError => error
  warn "#{name}: #{error.message.lines.first.strip}"
  exit 1
end
